"""Map tool/llm traces → inspector timeline events."""
from __future__ import annotations


def traces_to_events(traces: list[dict], *, request_text: str) -> list[dict]:
    events = [
        {"step": "Request received", "ok": True, "detail": request_text[:120]},
    ]
    tool_rows = [t for t in traces if t.get("kind") == "tool"]
    usage_rows = [t for t in traces if t.get("kind") == "llm_usage"]

    if tool_rows:
        first = tool_rows[0]
        events.append({
            "step": "Tool selected",
            "ok": True,
            "detail": first.get("tool_name"),
        })
        events.append({
            "step": "Arguments validated",
            "ok": True,
            "detail": str(first.get("arguments")),
        })

    for t in tool_rows:
        status = t.get("http_status")
        ok = bool(t.get("ok"))
        events.append({
            "step": "Authorization / Jira API",
            "ok": ok,
            "detail": f"{t.get('tool_name')} → HTTP {status}" + (f" · {t.get('error')}" if t.get("error") else ""),
        })

    if any(t.get("tool_name") == "get_sprint_issues" and t.get("ok") for t in tool_rows):
        events.append({"step": "Evidence generated", "ok": True, "detail": "sprint_health_evidence"})

    for u in usage_rows:
        events.append({
            "step": "LLM usage recorded",
            "ok": True,
            "detail": f"{u.get('source')} · tokens={u.get('total_tokens')} · simulated={u.get('simulated', False)}",
        })

    events.append({"step": "Final response", "ok": True, "detail": "ready"})
    return events
