"""Agent loop: guards -> LLM -> (approval) -> tool -> observation, streaming every step as events."""
from app.approvals import ApprovalManager, needs_approval
from app.events import Run
from app.guards import BudgetGuard, redact_output, scan_tool_output
from app.tools import ToolRegistry


async def run_agent(run: Run, llm, tools: ToolRegistry, approvals: ApprovalManager, *,
                    max_iterations: int, max_tokens: int) -> None:
    budget = BudgetGuard(max_tokens, max_iterations)
    messages = [{"role": "user", "content": run.goal}]
    run.emit("start", goal=run.goal)
    try:
        while True:
            budget.next_iteration()
            if budget.iterations_exceeded:
                run.emit("error", kind="iteration_limit", status="budget_exceeded",
                         message=f"Stopped: iteration limit of {max_iterations} reached.")
                return run.finish("budget_exceeded")

            step = await llm.next_step(messages, tools.describe())
            tk = step.get("tokens", {})
            p, c = int(tk.get("prompt", 0)), int(tk.get("completion", 0))
            run.add_usage(p, c)
            budget.add_tokens(p + c)
            run.steps += 1
            run.emit("thought", text=step.get("thought", ""), tokens=p + c, total_tokens=run.tokens,
                     iteration=budget.iterations)

            if budget.tokens_exceeded:
                run.emit("error", kind="token_budget", status="budget_exceeded",
                         message=f"Stopped: token budget of {max_tokens} exceeded ({run.tokens} used).")
                return run.finish("budget_exceeded")

            if step.get("final"):
                answer = redact_output(step["final"])
                run.emit("final", status="completed", answer=answer, tokens=run.tokens,
                         cost=round(run.cost, 6), steps=run.steps)
                return run.finish("completed")

            action = step.get("action")
            if not action:
                run.emit("error", kind="bad_step", status="error", message="Model returned neither an action nor a final answer.")
                return run.finish("error")

            name, args = action.get("tool"), action.get("args", {})
            tool = tools.get(name)
            if tool is None or tool.validate(args):
                msg = f"Unknown tool '{name}'" if tool is None else tool.validate(args)
                run.emit("tool_result", tool=name, ok=False, result=msg)
                messages.append({"role": "user", "content": f"Tool error: {msg}"})
                continue

            run.emit("tool_call", tool=name, args=args, risk=tool.risk)

            if needs_approval(tool.risk):
                appr = approvals.request(run.id, name, args, tool.risk)
                run.status = "waiting_approval"
                run.emit("pending_approval", approval_id=appr.id, tool=name, args=args, risk=tool.risk)
                decision = await approvals.wait(appr)
                run.status = "running"
                run.emit("approval_resolved", approval_id=appr.id, decision=decision, tool=name)
                if decision != "approved":
                    run.emit("tool_result", tool=name, ok=False, result=f"Action {decision} by human; not executed.")
                    messages.append({"role": "user", "content": f"Action {name} was {decision}. Do not retry it."})
                    run.rejected = True
                    continue

            try:
                result = str(tool.fn(**args))
                ok = True
            except Exception as e:  # tool failures are observations, not crashes
                result, ok = f"Tool failed: {e}", False

            scan = scan_tool_output(result)
            if not scan.allowed:
                run.emit("blocked", category=scan.category, reason=scan.reason, tool=name)
                result, ok = "[withheld: suspicious content]", False
            run.emit("tool_result", tool=name, ok=ok, result=redact_output(result))
            messages.append({"role": "user", "content": f"Observation from {name}: {result}"})
    except Exception as e:
        run.emit("error", kind="exception", status="error", message=f"{type(e).__name__}: {e}")
        run.finish("error")
