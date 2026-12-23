"""LLM Gateway: one generate() call in front of every provider, with a circuit breaker and failover."""
import json
import os
import re
import time
import urllib.error
import urllib.request

TIMEOUT_S = 8
BREAKER_FAILURES = 2
BREAKER_COOLDOWN_S = 30


def _post(url, headers, body):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", "User-Agent": "ops-assistant-poc/1.0", **headers})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
        return json.load(r)


def groq(system, prompt, _chunks):
    r = _post("https://api.groq.com/openai/v1/chat/completions", {"Authorization": "Bearer " + os.environ["GROQ_API_KEY"]}, {
        "model": os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"), "temperature": 0, "max_tokens": 1200,
        **({"reasoning_effort": "low"} if "gpt-oss" in os.getenv("GROQ_MODEL", "openai/gpt-oss-120b") else {}),
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]})
    return r["choices"][0]["message"]["content"]


def gemini(system, prompt, _chunks):
    model = os.getenv("GEMINI_MODEL", "gemini-flash-latest")
    r = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", {"x-goog-api-key": os.environ["GEMINI_API_KEY"]}, {
        "systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": [{"text": prompt}]}]})  # no temperature: Gemini has deprecated it
    return "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"] if not p.get("thought"))


def tidy(text):
    """Models vary in spaces, hyphens and citation brackets. Make them uniform before the Grounding Check."""
    text = re.sub(r"[\u00a0\u202f\u2009]", " ", text or "").replace("\u2011", "-")
    text = re.sub(r"\u3010(\d+)[^\u3011]*\u3011", r"[\1]", text)
    return re.sub(r"\[(\d+(?:\s*,\s*\d+)+)\]", lambda m: "".join(f"[{n.strip()}]" for n in m[1].split(",")), text).strip()


def extractive(_system, _prompt, chunks):
    """No LLM: quotes the best matching clause. Used without keys, and as the last fallback."""
    return f"{chunks[0]['body']} [1]"


class Gateway:
    def __init__(self):
        live = [(n, f) for n, f, key in (("groq", groq, "GROQ_API_KEY"), ("gemini", gemini, "GEMINI_API_KEY")) if os.getenv(key)]
        self.live = bool(live)
        self.providers = live or [("mock-primary", extractive), ("mock-secondary", extractive)]
        self.fails, self.open_until = {}, {}

    def generate(self, system, prompt, chunks, primary_down=False, all_down=False):
        """Returns (text, provider, attempts). Never raises: the last resort needs no LLM."""
        attempts = []
        for i, (name, fn) in enumerate(self.providers):
            if self.open_until.get(name, 0) > time.time():
                attempts.append(f"{name}: circuit open")
                continue
            try:
                if all_down or (primary_down and i == 0):
                    raise ConnectionError("simulated outage")
                text = tidy(fn(system, prompt, chunks))
                if not text:
                    raise ValueError("empty response")
                self.fails[name] = 0
                attempts.append(f"{name}: ok")
                return text, name, attempts
            except Exception as e:
                code = f" {e.code}" if isinstance(e, urllib.error.HTTPError) else ""
                attempts.append(f"{name}: {type(e).__name__}{code}")
                if not (all_down or primary_down):   # simulated faults must not poison the breaker
                    self.fails[name] = self.fails.get(name, 0) + 1
                    if self.fails[name] >= BREAKER_FAILURES:
                        self.open_until[name], self.fails[name] = time.time() + BREAKER_COOLDOWN_S, 0
        attempts.append("extractive-fallback: ok")
        return extractive(system, prompt, chunks), "extractive-fallback", attempts
