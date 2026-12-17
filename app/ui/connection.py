"""Connection checks for header status (no secrets)."""
from __future__ import annotations
import os
import httpx

MOCK_JIRA_URL = os.environ.get("MOCK_JIRA_URL", "http://127.0.0.1:8001")


def mock_jira_ok() -> bool:
    try:
        r = httpx.get(f"{MOCK_JIRA_URL}/docs", timeout=2.0)
        return r.status_code < 500
    except Exception:
        return False


def live_env_ok() -> bool:
    return bool(os.environ.get("OPENAI_API_KEY") and os.environ.get("OPENAI_MODEL"))


def status_label(mode: str) -> tuple[str, str]:
    """Return (label, kind) kind in ok|warn|err."""
    jira = mock_jira_ok()
    if mode == "Mock":
        if jira:
            return "Connected · Mock Jira", "ok"
        return "Mock Jira unreachable (:8001)", "err"
    if not jira:
        return "Jira down · Live needs :8001", "err"
    if not live_env_ok():
        return "Live: missing OPENAI_API_KEY / OPENAI_MODEL", "warn"
    return "Connected · Live ready", "ok"
