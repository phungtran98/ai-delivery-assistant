"""Streamlit workspace for creating and reviewing project reports."""
from collections import Counter
from datetime import date, timedelta
from html import escape
import os
import re

import httpx
import streamlit as st

from app.agent.analyze import sprint_health_evidence
from app.report_auth import PROJECTS, ReportActor, demo_token

_STATUSES = {
    "draft": "Draft", "awaiting_review": "Pending review", "approved": "Approved", "rejected": "Rejected",
}
_CITATIONS = re.compile(r"\[([A-Z0-9,: -]+)\](?![\[(])")

_ERRORS = {
    "report_approval_required": "A PM must approve this version before it can be sent.",
    "report_evidence_incomplete": "Generate a draft with complete evidence before sending.",
    "report_version_changed": "The report has a newer version. Reload it before continuing.",
    "report_invalid_transition": "The report has changed status. Reload it before continuing.",
    "report_under_review": "This version is waiting for a PM decision.",
    "report_pm_required": "Only the PM account can make a review decision.",
    "report_sources_unavailable": "The report sources are unavailable. Check Jira and the document index.",
}


def _request(method, path, actor, payload=None):
    api = os.environ.get("DELIVERY_API_URL", "http://127.0.0.1:8000").rstrip("/")
    try:
        response = httpx.request(
            method, api + path, headers={
                "Authorization": f"Bearer {demo_token(actor)}",
                "X-Allowed-Project": actor.project_id,
            }, json=payload, timeout=120.0,
        )
        response.raise_for_status()
        return response.json()
    except KeyError:
        st.error("The local review accounts are not configured.")
    except httpx.HTTPStatusError as exc:
        try:
            detail = exc.response.json().get("detail")
        except ValueError:
            detail = None
        if isinstance(detail, dict):
            detail = detail.get("error")
        message = _ERRORS.get(detail) if isinstance(detail, str) else None
        st.error(message or f"The report request failed (HTTP {exc.response.status_code}).")
    except httpx.RequestError:
        st.error("The Delivery Assistant API is unavailable.")
    return None


def _feedback(message):
    st.session_state["weekly_report_feedback"] = message
    st.rerun()


def _generate(actor):
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    with st.form("weekly_generate"):
        fields = st.columns(3)
        sprint_id = fields[0].number_input("Sprint", min_value=1, value=12, step=1)
        start = fields[1].date_input("Period start", value=week_start)
        end = fields[2].date_input("Period end", value=week_start + timedelta(days=4))
        generate = st.form_submit_button("Generate draft", type="primary")
    if generate:
        with st.spinner("Gathering project documents and sprint issues…"):
            report = _request("POST", "/reports/generate", actor, {
                "project_id": actor.project_id, "sprint_id": sprint_id,
                "period_start": start.isoformat(), "period_end": end.isoformat(),
            })
        if report is not None:
            st.session_state[f"weekly_selected_{actor.project_id}"] = report["report_id"]
            _feedback("Draft generated.")


def _action(actor, current, action, reason=None):
    result = _request("POST", f'/reports/{current["report_id"]}/actions', actor, {
        "version": current["version"], "action": action, "reason": reason,
    })
    if result is not None:
        if actor.role == "pm" and action in ("approve", "reject"):
            st.session_state[f"weekly_show_decision_{actor.project_id}"] = current["report_id"]
        messages = {
            "submit": "Version submitted for PM review.",
            "approve": "Version approved.",
            "reject": "Version rejected.",
            "send": "Simulated send recorded.",
        }
        _feedback(messages[action])


def _review_controls(actor, report, sent):
    status = report["status"]
    if status != "awaiting_review":
        with st.expander("Edit report"):
            key = f'weekly_editor_{report["report_id"]}_{report["version"]}'
            with st.form(key):
                content = st.text_area("Draft text", value=report["content"], height=320, key=f"{key}_text")
                save = st.form_submit_button("Save revision")
            if save:
                response = _request("PATCH", f'/reports/{report["report_id"]}', actor, {
                    "version": report["version"], "content": content,
                })
                if response is not None:
                    _feedback(f'Report saved as v{response["version"]}.')

    if status == "draft" and st.button("Submit for review", type="primary"):
        _action(actor, report, "submit")

    if status == "awaiting_review":
        if actor.role == "pm":
            with st.form("weekly_pm_decision"):
                note = st.text_input("Review note", placeholder="Explain the decision or what needs revision")
                left, right = st.columns(2)
                approve = left.form_submit_button("Approve", type="primary")
                reject = right.form_submit_button("Reject")
            if approve or reject:
                _action(actor, report, "approve" if approve else "reject", note.strip() or None)
        else:
            st.info("Waiting for a PM decision. Switch to the PM demo account to review this version.")

    if status == "approved":
        complete = not report["missing_sources"] and bool(report["evidence"])
        if sent:
            st.success("Simulated send recorded for this version.")
        elif not complete:
            st.warning("This version has incomplete evidence. Sending is blocked.")
        elif st.button("Send approved report (simulation)", type="primary"):
            _action(actor, report, "send")


def _evidence_ref(item):
    return f'{item["doc_id"]}:{item["chunk_index"]}' if "doc_id" in item else item["issue_key"]


def _link_evidence(content, anchors):
    def link(match):
        refs = [ref.strip() for ref in match[1].split(",")]
        if not all(ref in anchors for ref in refs):
            return match[0]
        return " · ".join(f"[{ref}](#{anchors[ref]})" for ref in refs)

    return _CITATIONS.sub(link, content)


def _evidence(items, anchors):
    st.subheader("Evidence")
    if not items:
        st.info("This version has no saved evidence.")
        return
    for group, docs in (("Documents", True), ("Jira", False)):
        sources = [item for item in items if ("doc_id" in item) == docs]
        if not sources:
            continue
        st.markdown(f"**{group}**")
        for item in sources:
            ref = _evidence_ref(item)
            if docs:
                heading = f'{item["doc_id"]} · Chunk {item["chunk_index"]}'
                detail = item["source_path"]
                passage = item["passage"]
            else:
                heading = ref
                detail = item["status"]
                if item["due_date"]:
                    detail += f' · Due {item["due_date"]}'
                passage = item["blocker"] or ""
            st.markdown(
                f'<article id="{anchors[ref]}" class="weekly-evidence" tabindex="-1">'
                f'<strong>{escape(heading)}</strong><small>{escape(detail)}</small>'
                f'<p>{escape(passage)}</p></article>',
                unsafe_allow_html=True,
            )


def _summary(current, version, number, events):
    st.subheader(f'{current["project_id"]} · Sprint {current["sprint_id"]}')
    st.caption(f'{current["period_start"]} to {current["period_end"]} · v{number} · {_STATUSES[version["status"]]}')
    submission = next((event for event in reversed(events)
                       if event["version"] == number and event["action"] == "submitted"), None)
    if submission:
        st.caption(f'Submitted by {submission["actor_id"]} · {submission["occurred_at"]}')
    missing = version["missing_sources"]
    if missing or not version["evidence"]:
        detail = ", ".join("project documents" if name == "rag" else "Jira" for name in missing)
        st.warning(f"Sending is blocked for this version. Missing evidence: {detail or 'no sources saved'}.")
    issues = [item for item in version["evidence"] if "issue_key" in item]
    if "jira" not in missing and (issues or (current["generation_run_id"] and version["evidence"])):
        metrics = sprint_health_evidence(issues, date.fromisoformat(current["period_end"]))
        cards = st.columns(3)
        cards[0].metric("Sprint issues", len(issues))
        cards[1].metric("Overdue", len(metrics["overdue"]))
        cards[2].metric("Blocked", len(metrics["blocked"]))


def render_weekly_report():
    st.header("Weekly report")
    controls = st.columns(2)
    project = controls[0].selectbox("Project", PROJECTS, index=1, key="weekly_project")
    role = controls[1].radio("Demo account", ["Member", "PM"], horizontal=True, key="weekly_role")
    actor = ReportActor(project, "pm" if role == "PM" else "member")

    if message := st.session_state.pop("weekly_report_feedback", None):
        st.success(message)

    if actor.role == "member":
        with st.expander("Create a draft"):
            _generate(actor)
    available = _request("GET", "/reports", actor)
    if available is None:
        return

    selector_key = f"weekly_selected_{project}"
    if actor.role == "pm":
        pending = [item for item in available if item["status"] == "awaiting_review"]
        scope_key = f"weekly_scope_{project}"
        if decided := st.session_state.pop(f"weekly_show_decision_{project}", None):
            st.session_state[scope_key] = "all"
            st.session_state[selector_key] = decided
        review_scope = st.radio(
            "Reports to show", ["pending", "all"], key=scope_key, horizontal=True,
            format_func=lambda value: f"Pending review ({len(pending)})" if value == "pending" else "All reports",
        )
        available = pending if review_scope == "pending" else available
    if not available:
        st.info("No reports in this view." if actor.role == "pm" else "Generate a draft to start reviewing reports.")
        return

    reports = {item["report_id"]: item for item in available}
    if st.session_state.get(selector_key) not in reports:
        st.session_state[selector_key] = next(iter(reports))
    prefixes = Counter(key[:8] for key in reports)
    selected = st.selectbox(
        "Saved report", list(reports), key=selector_key,
        format_func=lambda key: (
            f'Sprint {reports[key]["sprint_id"]} · {reports[key]["period_start"]} to '
            f'{reports[key]["period_end"]} · {_STATUSES[reports[key]["status"]]} · '
            f'{key if prefixes[key[:8]] > 1 else key[:8]}'
        ),
    )
    history = _request("GET", f"/reports/{selected}/history", actor)
    if history is None:
        return

    current = history["report"]
    versions = {item["version"]: item for item in history["versions"]}
    number = current["version"]
    if len(versions) > 1:
        number = st.selectbox("Version", list(versions), format_func=lambda key: f"v{key}",
                              key=f'weekly_version_{selected}_{current["version"]}')
    version = versions[number]
    _summary(current, version, number, history["events"])

    if number == current["version"]:
        sent = any(event["action"] == "sent" and event["version"] == number for event in history["events"])
        _review_controls(actor, current, sent)

    anchors = {_evidence_ref(item): f"weekly-evidence-{i}" for i, item in enumerate(version["evidence"], 1)}
    article, sources = st.columns([3, 2], gap="large")
    with article:
        st.markdown(_link_evidence(version["content"], anchors))
    with sources:
        _evidence(version["evidence"], anchors)

    with st.expander("Review history", expanded=bool(history["events"])):
        if history["events"]:
            st.table([
                {
                    "Version": f'v{event["version"]}',
                    "Action": event["action"],
                    "Account": event["actor_id"],
                    "Time": event["occurred_at"],
                    "Note": event["reason"] or "",
                }
                for event in history["events"]
            ])
        else:
            st.caption("No review actions yet.")
