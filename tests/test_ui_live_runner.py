"""P2: live_runner evidence helper (không gọi LLM)."""
from app.ui.events import traces_to_events
from app.ui.modes import live_runner


def test_maybe_evidence_skips_without_sprint_tool():
    evidence, metrics, summary = live_runner._maybe_evidence(
        [{"kind": "tool", "tool_name": "get_project_info", "ok": True}],
        "ALPHA",
    )
    assert evidence is None
    assert metrics is None
    assert summary is None


def test_live_events_mark_non_simulated_usage():
    traces = [
        {
            "kind": "tool",
            "tool_name": "get_sprint_issues",
            "arguments": {"project_key": "ALPHA", "sprint_id": 12},
            "ok": True,
            "http_status": 200,
        },
        {"kind": "llm_usage", "source": "run_jira_agent", "total_tokens": 100, "simulated": False},
    ]
    events = traces_to_events(traces, request_text="health")
    assert any(e["step"] == "Evidence generated" for e in events)
    assert any("run_jira_agent" in (e.get("detail") or "") for e in events)
