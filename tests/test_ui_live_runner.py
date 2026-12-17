"""P2: live_runner trả về final_output agent (không LLM summary riêng)."""
from app.ui.events import traces_to_events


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
    assert any(e["step"] == "Tool selected" for e in events)
    assert any("run_jira_agent" in (e.get("detail") or "") for e in events)
