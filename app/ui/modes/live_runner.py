"""
Live execution: Agents SDK + tool traces thật.
Câu trả lời cuối = result.final_output (không gọi LLM summary riêng).
"""
from __future__ import annotations
from typing import Any

from app.agent.runner import run_jira_agent
from app.ui.events import traces_to_events


def run_live(
    message: str,
    *,
    allowed_project: str,
    scenario_id: str | None = None,
) -> dict[str, Any]:
    result, traces = run_jira_agent(
        message, allowed_project=allowed_project, scenario_id=scenario_id or "LIVE"
    )

    for t in traces:
        if t.get("kind") == "llm_usage":
            t["simulated"] = False

    final_text = getattr(result, "final_output", None) or str(result)
    events = traces_to_events(traces, request_text=message)
    return {
        "ok": True,
        "final_text": final_text,
        "traces": traces,
        "evidence": None,
        "health_metrics": None,
        "events": events,
        "error": None,
        "simulated": False,
    }
