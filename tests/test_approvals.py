import asyncio

import pytest

from app.approvals import READ, SEND_DELETE, WRITE, ApprovalManager, needs_approval


def test_risk_policy():
    assert not needs_approval(READ)
    assert needs_approval(WRITE) and needs_approval(SEND_DELETE)


def test_approve_and_reject():
    async def go():
        m = ApprovalManager(timeout=2)
        a = m.request("r1", "update_crm", {"x": 1}, WRITE)
        assert m.pending() == [a] and m.get(a.id) is a
        m.resolve(a.id, True)
        assert await m.wait(a) == "approved"
        b = m.request("r1", "send_email", {}, SEND_DELETE)
        m.resolve(b.id, False)
        assert await m.wait(b) == "rejected"
        assert m.pending() == []
    asyncio.run(go())


def test_resolve_errors():
    m = ApprovalManager()
    with pytest.raises(KeyError):
        m.resolve("nope", True)
    a = m.request("r", "t", {}, WRITE)
    m.resolve(a.id, True)
    with pytest.raises(ValueError):
        m.resolve(a.id, False)
    assert a.to_dict()["status"] == "approved"


def test_timeout_expires():
    async def go():
        m = ApprovalManager(timeout=0.05)
        a = m.request("r", "t", {}, WRITE)
        assert await m.wait(a) == "expired"
    asyncio.run(go())
