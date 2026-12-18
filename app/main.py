"""FastAPI app: start runs, stream steps over SSE, approve/reject actions, replay past runs."""
import asyncio
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

from app.agent import run_agent
from app.approvals import ApprovalManager
from app.config import get_settings
from app.events import RUNS, create_run, get_run, list_audit_runs, read_audit
from app.guards import check_input
from app.llm import OpenAILLM, ScriptedLLM
from app.tools import build_default_registry

app = FastAPI(title="Business Operations AI Agent")
approvals = ApprovalManager(timeout=get_settings().approval_timeout)
tools = build_default_registry()
_tasks: set[asyncio.Task] = set()
UI_DIR = Path(__file__).resolve().parent.parent / "ui"


class RunRequest(BaseModel):
    goal: str


def make_llm(goal: str):
    s = get_settings()
    if s.openai_api_key:
        return OpenAILLM(s.openai_api_key, s.openai_model)
    return ScriptedLLM.for_goal(goal)  # offline demo mode


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(UI_DIR / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/runs")
async def start_run(req: RunRequest):
    s = get_settings()
    run = create_run(req.goal[:s.max_goal_chars + 1])
    run.emit("start", goal=run.goal[:500])
    guard = check_input(req.goal, s.max_goal_chars)
    if not guard.allowed:
        run.emit("blocked", category=guard.category, reason=guard.reason, status="blocked")
        run.finish("blocked")
        return JSONResponse(status_code=422, content={"blocked": True, "run_id": run.id,
                                                      "category": guard.category, "reason": guard.reason})
    # run_agent emits its own "start"; drop the duplicate one we emitted for the blocked path
    run.events.clear()
    task = asyncio.create_task(run_agent(run, make_llm(req.goal), tools, approvals,
                                         max_iterations=s.max_iterations, max_tokens=s.max_tokens_per_run))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
    return {"run_id": run.id, "status": run.status}


@app.get("/runs")
def list_runs():
    """Past runs from the audit trail (survives restarts) - powers the replay view."""
    return list_audit_runs()


@app.get("/runs/{run_id}")
def run_status(run_id: str):
    run = get_run(run_id)
    if not run:
        raise HTTPException(404, "Run not found")
    return run.summary()


@app.get("/runs/{run_id}/events")
async def stream_events(run_id: str):
    run = get_run(run_id)
    if not run:
        raise HTTPException(404, "Run not found")

    async def gen():
        cursor = 0
        while True:
            while cursor < len(run.events):
                yield f"data: {json.dumps(run.events[cursor])}\n\n"
                cursor += 1
            if run.finished is not None and cursor >= len(run.events):
                yield f"event: done\ndata: {json.dumps(run.summary())}\n\n"
                return
            await asyncio.sleep(0.1)

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/runs/{run_id}/replay")
def replay(run_id: str):
    events = read_audit(run_id)
    if not events:
        raise HTTPException(404, "No audit trail for this run")
    return events


@app.get("/pending-actions")
def pending_actions():
    return [a.to_dict() for a in approvals.pending()]


def _resolve(approval_id: str, approve: bool):
    try:
        return approvals.resolve(approval_id, approve).to_dict()
    except KeyError:
        raise HTTPException(404, "Approval not found")
    except ValueError as e:
        raise HTTPException(409, str(e))


@app.post("/pending-actions/{approval_id}/approve")
def approve(approval_id: str):
    return _resolve(approval_id, True)


@app.post("/pending-actions/{approval_id}/reject")
def reject(approval_id: str):
    return _resolve(approval_id, False)
