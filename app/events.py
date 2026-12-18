"""Run state, event stream and the JSONL audit trail (used by SSE and by replay)."""
import json
import threading
import time
import uuid
from pathlib import Path

from app.config import get_settings

_lock = threading.Lock()
RUNS: dict[str, "Run"] = {}


class Run:
    def __init__(self, goal: str):
        self.id = uuid.uuid4().hex[:12]
        self.goal = goal
        self.status = "running"  # running | waiting_approval | completed | blocked | rejected | budget_exceeded | error
        self.events: list[dict] = []
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.cost = 0.0
        self.started = time.time()
        self.finished: float | None = None
        self.steps = 0
        self.rejected = False

    @property
    def tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    @property
    def duration(self) -> float:
        return round((self.finished or time.time()) - self.started, 3)

    def add_usage(self, prompt: int, completion: int) -> None:
        s = get_settings()
        self.prompt_tokens += prompt
        self.completion_tokens += completion
        self.cost += prompt / 1000 * s.price_in + completion / 1000 * s.price_out

    def emit(self, type_: str, **data) -> dict:
        ev = {"run_id": self.id, "seq": len(self.events), "type": type_, "ts": round(time.time(), 3), **data}
        self.events.append(ev)
        _audit(ev)
        return ev

    def finish(self, status: str) -> None:
        self.status = status
        self.finished = time.time()

    def summary(self) -> dict:
        return {
            "id": self.id, "goal": self.goal, "status": self.status, "steps": self.steps,
            "tokens": self.tokens, "cost": round(self.cost, 6), "duration": self.duration,
        }


def _audit(ev: dict) -> None:
    path = Path(get_settings().audit_log)
    with _lock:
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")


def create_run(goal: str) -> Run:
    run = Run(goal)
    RUNS[run.id] = run
    return run


def get_run(run_id: str) -> Run | None:
    return RUNS.get(run_id)


def read_audit(run_id: str) -> list[dict]:
    path = Path(get_settings().audit_log)
    if not path.exists():
        return []
    out = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if ev.get("run_id") == run_id:
                out.append(ev)
    return out


def list_audit_runs() -> list[dict]:
    """Past runs reconstructed from the audit file (survives server restarts)."""
    path = Path(get_settings().audit_log)
    runs: dict[str, dict] = {}
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        for line in f:
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            r = runs.setdefault(ev["run_id"], {"id": ev["run_id"], "goal": "", "status": "unknown", "ts": ev["ts"]})
            if ev["type"] == "start":
                r["goal"] = ev.get("goal", "")
            if ev["type"] in ("final", "blocked", "error", "rejected"):
                r["status"] = ev.get("status", ev["type"])
    return sorted(runs.values(), key=lambda r: r["ts"], reverse=True)
