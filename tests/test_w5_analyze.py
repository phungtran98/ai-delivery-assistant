"""Checkpoint: overdue/blocked khớp HUONG_DAN với as_of=2026-11-18."""
from datetime import date
import pytest
from fastapi.testclient import TestClient

from app.mock_jira import app
from app.agent import context, tools
from app.agent.analyze import (
    blocked_issue_keys,
    overdue_issue_keys,
    sprint_health_evidence,
)

AS_OF = date(2026, 11, 18)


@pytest.fixture()
def jira_client():
    client = TestClient(app)
    tools.set_http_client(client)
    yield client
    tools.set_http_client(None)
    context.set_allowed_project(None)


def _alpha_sprint_12() -> list[dict]:
    context.set_allowed_project("ALPHA")
    return tools.get_sprint_issues("ALPHA", 12)


def test_overdue_blocked_keys_match_guide(jira_client):
    issues = _alpha_sprint_12()
    overdue = overdue_issue_keys(issues, AS_OF)
    blocked = blocked_issue_keys(issues)
    assert overdue == ["ALPHA-102", "ALPHA-103", "ALPHA-105", "ALPHA-107"]
    assert blocked == ["ALPHA-103", "ALPHA-107"]


def test_sprint_health_evidence_closed_set(jira_client):
    ev = sprint_health_evidence(_alpha_sprint_12(), AS_OF)
    assert ev["as_of"] == "2026-11-18"
    assert [r["issue_key"] for r in ev["overdue"]] == [
        "ALPHA-102",
        "ALPHA-103",
        "ALPHA-105",
        "ALPHA-107",
    ]
    assert [r["issue_key"] for r in ev["blocked"]] == ["ALPHA-103", "ALPHA-107"]
    assert len(ev["allowed_issue_keys"]) == 10


def test_sprint_health_evidence_rejects_bad_input():
    with pytest.raises(TypeError):
        sprint_health_evidence([], "2026-11-18")  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        sprint_health_evidence("x", AS_OF)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        sprint_health_evidence([{"status": "Done"}], AS_OF)
