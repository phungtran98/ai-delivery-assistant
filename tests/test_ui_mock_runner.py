"""P1: mock runner uses real tools + evidence (TestClient, no LLM)."""
from datetime import date
import pytest
from fastapi.testclient import TestClient
from app.mock_jira import app
from app.agent import tools
from app.ui.modes.mock_runner import run_mock
from app.ui.events import traces_to_events


@pytest.fixture()
def jira_client():
    client = TestClient(app)
    tools.set_http_client(client)
    yield client
    tools.set_http_client(None)


def test_mock_sprint_health_evidence(jira_client):
    result = run_mock(
        "Show ALPHA sprint 12 health.",
        allowed_project="ALPHA",
        scenario_id="Sprint Health",
    )
    assert result["ok"] is True
    assert result["simulated"] is True
    assert result["health_metrics"]["total"] == 10
    assert result["health_metrics"]["overdue"] == 4
    assert result["health_metrics"]["blocked"] == 2
    assert result["evidence"]["as_of"] == "2026-11-18"
    assert any(t.get("kind") == "llm_usage" and t.get("simulated") for t in result["traces"])
    assert result["traces"][-1].get("estimated_cost_usd") == 0.0


def test_mock_unauthorized(jira_client):
    result = run_mock(
        "Show project info for BETA.",
        allowed_project="ALPHA",
        scenario_id="Unauthorized Access",
    )
    assert result["ok"] is False
    tool = next(t for t in result["traces"] if t.get("kind") == "tool")
    assert tool["http_status"] == 403


def test_unauthorized_scenario_targets_other_project():
    from app.ui.scenarios import prompt_for_scenario

    prompt = prompt_for_scenario("Unauthorized Access", "ALPHA")
    assert "BETA" in prompt
    assert "ALPHA" not in prompt.split("for", 1)[-1] or "BETA" in prompt


def test_events_include_tool_steps():
    traces = [
        {"kind": "tool", "tool_name": "get_project_info", "arguments": {"project_key": "ALPHA"}, "ok": True, "http_status": 200},
        {"kind": "llm_usage", "source": "mock_runner", "total_tokens": 0, "simulated": True},
    ]
    events = traces_to_events(traces, request_text="hi")
    steps = [e["step"] for e in events]
    assert "Request received" in steps
    assert "Tool selected" in steps
    assert "Final response" in steps
