# PoC instructions

You need Python 3.10 or newer. There is nothing to install. Run every command from the `poc` folder.

## Start the app

```
python source_code/app.py
```

Open the address it prints, normally http://127.0.0.1:8000. If another program uses that port, the app picks the next free one. Without API keys, the app answers by quoting the matching policy clause.

## Use a real LLM (optional)

1. In `source_code`, copy `.env.example` to `.env`.
2. Add a Groq key, a Gemini key, or both. With both, Groq answers and Gemini is the failover.
3. Restart the app.

Free tiers may train on what you send, so use synthetic data only. Never commit `.env`.

## Run the eval test cases

```
python eval_test_cases/run_evals.py
python eval_test_cases/run_evals.py --judge
```

The first command runs 23 checks: the 22 cases in `golden.json` plus one document-sync check. It exits with code 1 if a gate fails. The second adds an LLM judge and needs both keys. With keys, a run takes a few minutes because it waits between calls to stay inside free-tier limits. Each run saves its output in `eval_test_cases/last_run.txt`.

## Where the code is

| File in `source_code` | What it does |
|---|---|
| `app.py`, `index.html` | Web server and page |
| `assistant/pipeline.py` | Query Service: intent gate, history, routing, grounding check |
| `assistant/retrieval.py` | Ingestion and policy search |
| `assistant/tools.py`, `tool_contracts.json` | Read-only lookups with role checks |
| `assistant/gateway.py` | LLM Gateway with failover |
| `assistant/safeguards.py` | PII masking and injection check |
| `assistant/store.py` | Chat history, audit log, feedback |
| `data/` | Synthetic policies and records |
