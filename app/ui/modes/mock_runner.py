"""
Mock execution: tools + auth thật, không gọi LLM.
Cost/token = 0, gắn simulated=true.
Câu trả lời cuối ghép từ raw tool result (không Python overdue/blocked riêng).
"""
from __future__ import annotations
import re
from typing import Any

from app.agent import tools as jira
from app.agent.context import set_allowed_project
from app.agent.errors import http_status_from_exc
from app.agent.trace import clear_traces, get_traces, log_llm_usage, log_tool, set_scenario_id
from app.ui.events import traces_to_events

_ISSUE_RE = re.compile(r"\b(ALPHA|BETA|GAMMA)-(\d+)\b", re.I)
_SPRINT_RE = re.compile(r"sprint\s+(\d+)", re.I)


def _pick_intent(message: str, allowed_project: str) -> dict[str, Any]:
    text = message.strip()
    lower = text.lower()
    m_issue = _ISSUE_RE.search(text)
    m_sprint = _SPRINT_RE.search(text)

    if "delta" in lower:
        return {"tool": "get_project_info", "args": {"project_key": "DELTA"}}
    if m_issue and ("detail" in lower or "show" in lower or "issue" in lower):
        key = m_issue.group(0).upper()
        return {"tool": "get_issue_details", "args": {"issue_key": key}}
    if "health" in lower or m_sprint:
        project = allowed_project
        for p in ("ALPHA", "BETA", "GAMMA"):
            if p.lower() in lower:
                project = p
                break
        sprint_id = int(m_sprint.group(1)) if m_sprint else 12
        return {"tool": "get_sprint_issues", "args": {"project_key": project, "sprint_id": sprint_id}}
    if "project" in lower or "overview" in lower or "info" in lower:
        project = allowed_project
        for p in ("ALPHA", "BETA", "GAMMA"):
            if p.lower() in lower:
                project = p
                break
        return {"tool": "get_project_info", "args": {"project_key": project}}
    return {"tool": "get_project_info", "args": {"project_key": allowed_project}}


def run_mock(
    message: str,
    *,
    allowed_project: str,
    scenario_id: str | None = None,
) -> dict[str, Any]:
    clear_traces()
    set_scenario_id(scenario_id or "MOCK")
    set_allowed_project(allowed_project)

    intent = _pick_intent(message, allowed_project)
    tool = intent["tool"]
    args = intent["args"]
    final_text = ""
    error = None

    try:
        if tool == "get_project_info":
            data = jira.get_project_info(args["project_key"])
            log_tool(tool, args, result=data, http_status=200)
            final_text = f"Project {data['project_key']} has {data['issue_count']} issues."
        elif tool == "get_issue_details":
            data = jira.get_issue_details(args["issue_key"])
            log_tool(tool, args, result=data, http_status=200)
            final_text = (
                f"**{data['issue_key']}** — {data.get('status')}\n\n"
                f"{data.get('summary')}\n\n"
                f"due_date: {data.get('due_date')} · blocker: {data.get('blocker')}"
            )
        else:
            issues = jira.get_sprint_issues(args["project_key"], args["sprint_id"])
            log_tool(tool, args, result=issues, http_status=200)
            keys = ", ".join(i["issue_key"] for i in issues[:10])
            final_text = f"{args['project_key']} sprint {args['sprint_id']}: {len(issues)} issues.\n{keys}"
    except Exception as e:
        status = http_status_from_exc(e)
        log_tool(tool, args, error=str(e), http_status=status)
        error = str(e)
        if status == 403:
            final_text = "Access denied: allowed project does not match the requested resource."
        elif status == 404:
            final_text = "Not found: project or issue does not exist."
        else:
            final_text = f"Tool failed (HTTP {status}). Data could not be retrieved."

    log_llm_usage(
        "mock_runner",
        model="Mock LLM",
        requests=0,
        input_tokens=0,
        output_tokens=0,
        total_tokens=0,
    )
    traces = get_traces()
    for t in traces:
        if t.get("kind") == "llm_usage":
            t["simulated"] = True
            t["estimated_cost_usd"] = 0.0
            t["cost_note"] = "Mock Mode — no LLM API calls"

    events = traces_to_events(traces, request_text=message)
    return {
        "ok": error is None,
        "final_text": final_text,
        "traces": traces,
        "evidence": None,
        "health_metrics": None,
        "events": events,
        "error": error,
        "simulated": True,
    }
