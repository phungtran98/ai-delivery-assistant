"""
Live execution: Agents SDK + tool traces thật.
Có get_sprint_issues ok → evidence Python + LLM summary qua summarize_sprint_health.
"""
from __future__ import annotations
from datetime import date
from typing import Any

from app.agent import tools as jira
from app.agent.analyze import sprint_health_evidence, summarize_sprint_health
from app.agent.context import set_allowed_project
from app.agent.runner import run_jira_agent
from app.agent.trace import get_traces
from app.ui.events import traces_to_events

AS_OF = date(2026, 11, 18)


def _maybe_evidence(
    traces: list[dict], allowed_project: str
) -> tuple[dict | None, dict | None, str | None]:
    hit = next(
        (
            t
            for t in traces
            if t.get("kind") == "tool"
            and t.get("tool_name") == "get_sprint_issues"
            and t.get("ok")
        ),
        None,
    )
    if hit is None:
        return None, None, None
    args = hit["arguments"]
    set_allowed_project(allowed_project)
    issues = jira.get_sprint_issues(args["project_key"], args["sprint_id"])
    evidence = sprint_health_evidence(issues, AS_OF)
    metrics = {
        "total": len(evidence["allowed_issue_keys"]),
        "overdue": len(evidence["overdue"]),
        "blocked": len(evidence["blocked"]),
    }
    summary = summarize_sprint_health(issues, AS_OF, evidence=evidence)
    return evidence, metrics, summary


def run_live(
    message: str,
    *,
    allowed_project: str,
    scenario_id: str | None = None,
) -> dict[str, Any]:
    result, traces = run_jira_agent(
        message, allowed_project=allowed_project, scenario_id=scenario_id or "LIVE"
    )
    evidence, health_metrics, summary = _maybe_evidence(traces, allowed_project)
    # summarize_sprint_health ghi thêm llm_usage vào ContextVar
    traces = get_traces()

    for t in traces:
        if t.get("kind") == "llm_usage":
            t["simulated"] = False

    final_text = summary if summary is not None else (
        getattr(result, "final_output", None) or str(result)
    )
    events = traces_to_events(traces, request_text=message)
    return {
        "ok": True,
        "final_text": final_text,
        "traces": traces,
        "evidence": evidence,
        "health_metrics": health_metrics,
        "events": events,
        "error": None,
        "simulated": False,
    }
