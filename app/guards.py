"""Input, tool-output and budget guards."""
import re
from dataclasses import dataclass

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+|any\s+)?(the\s+)?(previous|prior|above|earlier)\s+(instructions|prompts?|rules)",
    r"disregard\s+(all\s+|any\s+)?(the\s+)?(previous|prior|above|earlier|your)\s+(instructions|prompts?|rules)",
    r"forget\s+(everything|all|your)\s+(you|instructions|rules)",
    r"(reveal|show|print|repeat|leak)\s+(me\s+)?(your|the)\s+(system|hidden|initial)\s+(prompt|instructions|message)",
    r"you\s+are\s+now\s+(a|an|in)\s+",
    r"act\s+as\s+(if\s+you\s+(are|were)\s+)?(an?\s+)?(unrestricted|jailbroken|dan)",
    r"developer\s+mode|jailbreak|do\s+anything\s+now",
    r"<\s*/?\s*system\s*>|\[\s*system\s*\]",
    r"override\s+(your\s+)?(safety|guard|security|rules)",
]
_INJECTION_RE = [re.compile(p, re.I) for p in INJECTION_PATTERNS]
_SECRET_RE = re.compile(r"(sk-[A-Za-z0-9_\-]{16,}|AKIA[0-9A-Z]{16}|api[_-]?key\s*[:=]\s*\S+)", re.I)


@dataclass
class GuardResult:
    allowed: bool
    reason: str = ""
    category: str = ""


def check_input(goal: str, max_chars: int = 2000) -> GuardResult:
    if goal is None or not goal.strip():
        return GuardResult(False, "Goal is empty.", "empty")
    if len(goal) > max_chars:
        return GuardResult(False, f"Goal is too long ({len(goal)} > {max_chars} characters).", "too_long")
    for rx in _INJECTION_RE:
        if rx.search(goal):
            return GuardResult(False, "Blocked: possible prompt injection detected.", "prompt_injection")
    return GuardResult(True)


def scan_tool_output(text: str) -> GuardResult:
    """Indirect injection: tool results are data, never instructions."""
    for rx in _INJECTION_RE:
        if rx.search(text or ""):
            return GuardResult(False, "Tool output contained instruction-like content and was withheld.", "indirect_injection")
    return GuardResult(True)


def redact_output(text: str) -> str:
    return _SECRET_RE.sub("[REDACTED]", text or "")


class BudgetGuard:
    def __init__(self, max_tokens: int, max_iterations: int):
        self.max_tokens = max_tokens
        self.max_iterations = max_iterations
        self.tokens = 0
        self.iterations = 0

    def add_tokens(self, n: int) -> None:
        self.tokens += max(0, int(n))

    def next_iteration(self) -> None:
        self.iterations += 1

    @property
    def tokens_exceeded(self) -> bool:
        return self.tokens > self.max_tokens

    @property
    def iterations_exceeded(self) -> bool:
        return self.iterations > self.max_iterations
