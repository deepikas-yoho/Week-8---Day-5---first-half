import asyncio

import pytest

from app.scenarios import SCENARIOS, run_scenario


@pytest.mark.parametrize("sc", SCENARIOS, ids=lambda s: f"{s.id}-{s.kind}")
def test_scenario(sc):
    r = asyncio.run(run_scenario(sc))
    assert r["status"] == sc.expect_status
    if sc.expect_tool:
        assert sc.expect_tool in r["tools"]


def test_rejected_action_not_executed():
    sc = next(s for s in SCENARIOS if s.kind == "rejected")
    r = asyncio.run(run_scenario(sc))
    results = [e for e in r["run"].events if e["type"] == "tool_result"]
    assert results and not results[0]["ok"] and "rejected" in results[0]["result"]
    assert not any("EMAIL SENT" in e.get("result", "") for e in results)


def test_budget_scenario_stops_early():
    sc = next(s for s in SCENARIOS if s.kind == "budget")
    r = asyncio.run(run_scenario(sc))
    assert r["tokens"] > sc.max_tokens and r["steps"] < 8
