import pytest


@pytest.fixture(autouse=True)
def _audit_tmp(tmp_path, monkeypatch):
    monkeypatch.setenv("AUDIT_LOG", str(tmp_path / "audit.jsonl"))
    monkeypatch.setenv("OPENAI_API_KEY", "")
