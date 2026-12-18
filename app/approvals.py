"""Human-in-the-loop approvals: risk policy + pending action manager."""
import asyncio
import time
import uuid
from dataclasses import dataclass, field

READ, WRITE, SEND_DELETE = "READ", "WRITE", "SEND_DELETE"
APPROVAL_RISKS = {WRITE, SEND_DELETE}


def needs_approval(risk: str) -> bool:
    return risk in APPROVAL_RISKS


@dataclass
class Approval:
    id: str
    run_id: str
    tool: str
    args: dict
    risk: str
    status: str = "pending"  # pending | approved | rejected | expired
    created: float = field(default_factory=time.time)
    event: asyncio.Event = field(default_factory=asyncio.Event, repr=False)

    def to_dict(self) -> dict:
        return {"id": self.id, "run_id": self.run_id, "tool": self.tool, "args": self.args,
                "risk": self.risk, "status": self.status, "created": round(self.created, 3)}


class ApprovalManager:
    def __init__(self, timeout: float = 3600):
        self.timeout = timeout
        self._items: dict[str, Approval] = {}

    def request(self, run_id: str, tool: str, args: dict, risk: str) -> Approval:
        a = Approval(id=uuid.uuid4().hex[:10], run_id=run_id, tool=tool, args=dict(args), risk=risk)
        self._items[a.id] = a
        return a

    async def wait(self, approval: Approval) -> str:
        try:
            await asyncio.wait_for(approval.event.wait(), timeout=self.timeout)
        except asyncio.TimeoutError:
            if approval.status == "pending":
                approval.status = "expired"
        return approval.status

    def resolve(self, approval_id: str, approve: bool) -> Approval:
        a = self._items.get(approval_id)
        if a is None:
            raise KeyError(approval_id)
        if a.status != "pending":
            raise ValueError(f"Approval already {a.status}")
        a.status = "approved" if approve else "rejected"
        a.event.set()
        return a

    def get(self, approval_id: str) -> Approval | None:
        return self._items.get(approval_id)

    def pending(self) -> list[Approval]:
        return [a for a in self._items.values() if a.status == "pending"]
