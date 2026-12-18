# Business Operations AI Agent (Capstone Part 3)

An AI agent that reasons step by step, calls tools, asks a human before risky actions, and shows
everything live in a browser UI. Includes guards, an audit trail, end-to-end scenarios and tests.

## Architecture

```
Browser (ui/index.html)
   |  POST /runs {goal}            -> input guard (blocked => 422 + reason)
   |  GET  /runs/{id}/events       <- Server-Sent Events: thought | tool_call | tool_result | pending_approval | final ...
   |  POST /pending-actions/{id}/approve|reject
   v
FastAPI (app/main.py)
   |-- app/guards.py      input guard (prompt injection, empty/too long), tool-output scan, secret redaction, BudgetGuard
   |-- app/agent.py       loop: LLM -> validate tool -> [approval] -> run tool -> observe (iteration + token limits)
   |-- app/approvals.py   risk policy (READ auto; WRITE / SEND_DELETE need approval) + pending-action manager (timeout)
   |-- app/tools.py       tool registry (name, description, risk, required args)
   |-- app/llm.py         OpenAI adapter, or ScriptedLLM (offline demo + deterministic tests)
   `-- app/events.py      run state + JSONL audit trail (audit.jsonl) -> powers the Replay view
```

Run statuses: `running`, `waiting_approval`, `completed`, `blocked`, `budget_exceeded`, `error`.

## Setup

```bash
python -m venv venv
venv\Scripts\activate            # Windows  (Linux/Mac: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env           # Linux/Mac: cp .env.example .env
```

Leave `OPENAI_API_KEY` empty to use the scripted offline LLM, or set it to use a real model.

### `.env.example`
```
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini
MAX_ITERATIONS=8
MAX_TOKENS_PER_RUN=4000
MAX_GOAL_CHARS=2000
PRICE_PER_1K_INPUT=0.00015
PRICE_PER_1K_OUTPUT=0.0006
APPROVAL_TIMEOUT_SECONDS=3600
AUDIT_LOG=audit.jsonl
```

## Run

```bash
uvicorn app.main:app --reload          # open http://127.0.0.1:8000
```

* Type a goal (or click an example chip) and press **Run agent**.
* `update CRM ...` / `send email ...` goals pause with **Approve / Reject** buttons.
* An injection attempt is blocked and shown in a red banner.
* **Replay a past run** (bonus): pick a run in the dropdown to replay it from `audit.jsonl`.

## Tests, coverage and scenarios

```bash
pytest -q --cov=app --cov-report=term-missing --cov-fail-under=80   # full suite (94% total)
pytest -q --cov=app.guards --cov=app.approvals --cov-report=term-missing   # guards + approval logic (100%)
python scripts/run_scenarios.py                                     # 8 scenarios -> SCENARIOS.md
```

## API

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/runs` | start a run (422 if blocked) |
| GET | `/runs/{id}/events` | SSE stream of steps |
| GET | `/runs`, `/runs/{id}`, `/runs/{id}/replay` | past runs, status, audit replay |
| GET | `/pending-actions` | actions waiting for a human |
| POST | `/pending-actions/{id}/approve` / `/reject` | resolve an action |

## Connecting your Day 4 tools

`app/tools.py` ships small offline stubs. Replace each tool's `fn` with your real function from `tools/`
(`query_sales_db`, `search_knowledge_base`, ...) and keep the risk levels; nothing else changes.
