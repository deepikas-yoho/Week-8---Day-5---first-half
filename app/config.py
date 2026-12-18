"""Settings are read from the environment on every call so tests can override them."""
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    openai_api_key: str
    openai_model: str
    max_iterations: int
    max_tokens_per_run: int
    max_goal_chars: int
    price_in: float
    price_out: float
    approval_timeout: float
    audit_log: str


def get_settings() -> Settings:
    g = os.getenv
    return Settings(
        openai_api_key=g("OPENAI_API_KEY", ""),
        openai_model=g("OPENAI_MODEL", "gpt-4o-mini"),
        max_iterations=int(g("MAX_ITERATIONS", "8")),
        max_tokens_per_run=int(g("MAX_TOKENS_PER_RUN", "4000")),
        max_goal_chars=int(g("MAX_GOAL_CHARS", "2000")),
        price_in=float(g("PRICE_PER_1K_INPUT", "0.00015")),
        price_out=float(g("PRICE_PER_1K_OUTPUT", "0.0006")),
        approval_timeout=float(g("APPROVAL_TIMEOUT_SECONDS", "3600")),
        audit_log=g("AUDIT_LOG", "audit.jsonl"),
    )
