"""Runs all 8 scenarios and writes a markdown table to SCENARIOS.md."""
import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("AUDIT_LOG", "audit.jsonl")

from app.scenarios import SCENARIOS, run_scenario  # noqa: E402


async def main():
    rows = ["| # | Type | Goal | Expected | Result | Steps | Tokens | Cost ($) | Time (s) | Pass |",
            "|---|------|------|----------|--------|-------|--------|----------|----------|------|"]
    failed = 0
    for sc in SCENARIOS:
        r = await run_scenario(sc)
        ok = r["status"] == sc.expect_status and (sc.expect_tool is None or sc.expect_tool in r["tools"])
        failed += not ok
        rows.append(f"| {sc.id} | {sc.kind} | {sc.goal[:45]} | {sc.expect_status} | {r['result']} | {r['steps']} | "
                    f"{r['tokens']} | {r['cost']:.6f} | {r['time_s']} | {'PASS' if ok else 'FAIL'} |")
    table = "\n".join(rows)
    print(table)
    Path("SCENARIOS.md").write_text("# End-to-end scenario results\n\n" + table + "\n", encoding="utf-8")
    sys.exit(1 if failed else 0)


asyncio.run(main())
