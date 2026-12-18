"""Tool registry with risk levels.
NOTE: the bodies below are small offline stubs so this project runs standalone.
Replace each `fn` with the real implementation from your Day 4 tools/ package
(the registry, risk levels and schemas stay exactly the same)."""
from dataclasses import dataclass
from typing import Callable

from app.approvals import READ, SEND_DELETE, WRITE


@dataclass
class Tool:
    name: str
    description: str
    risk: str
    required: list[str]
    fn: Callable[..., str]

    def validate(self, args: dict) -> str | None:
        missing = [k for k in self.required if k not in args]
        return f"Missing required args: {', '.join(missing)}" if missing else None


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def describe(self) -> list[dict]:
        return [{"name": t.name, "description": t.description, "risk": t.risk, "required_args": t.required}
                for t in self._tools.values()]


# ---- stub implementations -------------------------------------------------
def query_sales(period: str) -> str:
    data = {"last quarter": "Revenue 1,240,000; orders 8,420; top region South India",
            "last month": "Revenue 410,000; orders 2,790; top region South India"}
    return data.get(period.lower(), "Revenue 1,240,000; orders 8,420; top region South India")


def search_kb(query: str) -> str:
    return "KB: Refunds are allowed within 30 days of purchase with a valid receipt. (source: refund_policy.md)"


def fetch_live_data(source: str) -> str:
    return f"LIVE[{source}]: 1 USD = 83.2 INR (stubbed offline)"


def generate_report(title: str, data: str) -> str:
    return f"REPORT '{title}': {data[:120]}"


def draft_email(to: str, subject: str, body: str) -> str:
    return f"DRAFT to {to}: {subject}"


def update_crm(contact_id: str, field: str, value: str) -> str:
    return f"CRM updated: contact {contact_id} {field}={value}"


def send_email(to: str, subject: str, body: str) -> str:
    return f"EMAIL SENT to {to}: {subject}"


def delete_record(table: str, record_id: str) -> str:
    return f"DELETED {table}#{record_id}"


def build_default_registry() -> ToolRegistry:
    r = ToolRegistry()
    for t in [
        Tool("query_sales", "Read-only sales numbers for a period", READ, ["period"], query_sales),
        Tool("search_kb", "Search the internal knowledge base", READ, ["query"], search_kb),
        Tool("fetch_live_data", "Fetch live data from a public API", READ, ["source"], fetch_live_data),
        Tool("generate_report", "Build a report from data", READ, ["title", "data"], generate_report),
        Tool("draft_email", "Draft (not send) an email", READ, ["to", "subject", "body"], draft_email),
        Tool("update_crm", "Update a CRM field", WRITE, ["contact_id", "field", "value"], update_crm),
        Tool("send_email", "Send an email to a recipient", SEND_DELETE, ["to", "subject", "body"], send_email),
        Tool("delete_record", "Delete a record", SEND_DELETE, ["table", "record_id"], delete_record),
    ]:
        r.register(t)
    return r
