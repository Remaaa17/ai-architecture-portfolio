"""Internal Operations Assistant PoC. Run: python app.py, then open the address it prints."""
import json
import os
import pathlib
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent


def load_env():
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8-sig").splitlines():
            k, sep, v = line.strip().partition("=")
            if sep and v and not k.startswith("#"):
                os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


def free_port(port):
    """Windows lets two servers share a port silently, so look for an answer before binding."""
    for p in range(port, port + 20):
        with socket.socket() as s:
            s.settimeout(0.5)
            if s.connect_ex(("127.0.0.1", p)) != 0:
                return p
        print(f"Port {p} is used by another program, trying {p + 1}")
    raise SystemExit("No free port found. Set PORT to another number.")


def serve(port):
    from assistant.pipeline import Assistant
    from data import seed
    if not seed.DB.exists():
        seed.build()
    bot, lock = Assistant(), threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def send(self, code, body, kind="application/json"):
            body = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/":
                self.send(200, (ROOT / "index.html").read_bytes(), "text/html")
            elif self.path == "/health":
                self.send(200, {"status": "ok", "providers": [n for n, _ in bot.gateway.providers], "ingestion": bot.report})
            else:
                self.send(404, {"error": "not found"})

        def do_POST(self):
            try:
                d = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 20000)))
                with lock:  # one SQLite connection; the target design uses PostgreSQL and a pool
                    if self.path == "/ask":
                        # Demo only: the role comes from the page. In production it comes from the SSO token.
                        self.send(200, bot.ask(str(d["text"]), d["role"], "demo-" + d["role"], str(d["conversation_id"]), d.get("faults", [])))
                    elif self.path == "/feedback":
                        bot.feedback(d["trace_id"], "demo", int(d["rating"]), d["question"], d["answer"])
                        self.send(200, {"saved": True})
                    else:
                        self.send(404, {"error": "not found"})
            except (KeyError, ValueError, TypeError) as e:
                self.send(400, {"error": f"bad request: {type(e).__name__}"})

        def log_message(self, *a):
            pass

    print(f"LLM providers: {', '.join(n for n, _ in bot.gateway.providers)}\nOpen http://127.0.0.1:{port}  (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    load_env()
    serve(free_port(int(os.getenv("PORT", "8000"))))
