"""Streamlit workspace for creating and reviewing project reports."""
from collections import Counter
from datetime import date, timedelta
from typing import Any
from difflib import unified_diff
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
    "report_revision_evidence_mismatch": "Cite saved evidence on each changed line and keep the calculated sprint totals.",
    "report_pm_required": "Only the PM account can review or delete reports.",
    "report_not_found": "This report is no longer available. Reload the report list.",
    "report_sources_unavailable": "The report sources are unavailable. Check Jira and the document index.",
    "report_refresh_sources_incomplete": "Refresh requires both Jira and indexed documents. The current version was kept.",
}
_REVISION_ERRORS = {
    "sprint_totals": "Giữ nguyên dòng tổng số issue, quá hạn và bị chặn do hệ thống tính.",
    "missing_citation": "Dòng đã sửa cần trích dẫn nguồn đã lưu.",
    "unknown_citation": "Dòng đã sửa có mã trích dẫn không thuộc bằng chứng của phiên bản này.",
    "unsupported_fact": "Ngày, mã issue hoặc trạng thái trong dòng đã sửa không khớp với nguồn trích.",
}


def _request(method, path, actor, payload=None):
    api = os.environ.get("DELIVERY_API_URL", "http://127.0.0.1:8000").rstrip("/")
    try:
        response = httpx.request(
            method, api + path, headers={
                "Authorization": f"Bearer {demo_token(actor)}",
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
        if detail == "report_revision_evidence_mismatch":
            reason = exc.response.headers.get("X-Report-Revision-Reason")
            line = exc.response.headers.get("X-Report-Revision-Line")
            message = _REVISION_ERRORS.get(reason, message)
            if line:
                message = f"Dòng {line}: {message}"
        st.error(message or f"The report request failed (HTTP {exc.response.status_code}).")
    except httpx.RequestError:
        st.error("The Delivery Assistant API is unavailable.")
    return None


def _feedback(message):
    st.session_state["weekly_report_feedback"] = message
    st.rerun()


def _status_badge(status: str) -> str:
    css = {
        "draft": "weekly-status",
        "awaiting_review": "weekly-status weekly-status-awaiting_review",
        "approved": "weekly-status weekly-status-approved",
        "rejected": "weekly-status weekly-status-rejected",
    }[status]
    return f'<span class="{css}">{escape(_STATUSES[status])}</span>'


def _render_report_body(content: str, anchors: dict[str, str], issues: list[dict], as_of: date) -> None:
    blocks = re.split(r"(?m)^## ", content.strip())
    preamble = blocks.pop(0).strip()
    if preamble:
        st.markdown(_link_evidence(preamble, anchors))
    for block in blocks:
        if not block.strip():
            continue
        title, _, body = block.strip().partition("\n")
        st.markdown(f"#### {title}")
        if title == "Sprint tại ngày chốt" and issues:
            refs = ", ".join(issue["issue_key"] for issue in issues)
            body = body.rstrip().removesuffix(f" [{refs}]")
        if body.strip():
            st.markdown(_link_evidence(body.strip(), anchors))
        if title == "Sprint tại ngày chốt" and issues:
            _sprint_issue_table(issues, as_of, anchors)


def _sprint_issue_table(issues: list[dict], as_of: date, anchors: dict[str, str]) -> None:
    health = sprint_health_evidence(issues, as_of)
    overdue = {issue["issue_key"] for issue in health["overdue"]}
    blocked = {issue["issue_key"] for issue in health["blocked"]}
    with st.expander(f"Chi tiết Jira · {len(issues)} issue"):
        with st.container(key="weekly-sprint-issues"):
            st.table([
                {
                    "Issue": f'[{issue["issue_key"]}](#{anchors[issue["issue_key"]]})',
                    "Trạng thái": issue["status"],
                    "Hạn": issue["due_date"] or "—",
                    "Quá hạn": "Có" if issue["issue_key"] in overdue else "—",
                    "Bị chặn": "Có" if issue["issue_key"] in blocked else "—",
                }
                for issue in issues
            ])


def _generate(actor):
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    st.markdown('<p class="ja-panel-title">Create draft</p>', unsafe_allow_html=True)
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
            st.session_state.pop(f"weekly_member_panel_{actor.project_id}", None)
            _feedback("Draft generated.")


def _action(actor, current, action, reason=None):
    result = _request("POST", f'/reports/{current["report_id"]}/actions', actor, {
        "version": current["version"], "action": action, "reason": reason,
    })
    if result is not None:
        if actor.role == "member" and action == "submit":
            st.session_state.pop(f"weekly_member_panel_{actor.project_id}", None)
        if actor.role == "pm" and action in ("approve", "reject"):
            st.session_state[f"weekly_show_decision_{actor.project_id}"] = current["report_id"]
        messages = {
            "submit": "Version submitted for PM review.",
            "approve": "Version approved.",
            "reject": "Version rejected.",
            "send": "Simulated send recorded.",
        }
        _feedback(messages[action])


def _edit_report(actor, report):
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


def _review_controls(actor, report, sent, action):
    status = report["status"]
    if actor.role == "pm" and status == "draft" and st.button("Submit for review", type="primary"):
        _action(actor, report, "submit")

    if status == "awaiting_review":
        if actor.role == "pm" and action == "decide":
            with st.form(f'weekly_pm_decision_{report["report_id"]}_{report["version"]}'):
                note = st.text_input("Review note", placeholder="Explain the decision or what needs revision")
                left, right = st.columns(2)
                approve = left.form_submit_button("Approve", type="primary")
                reject = right.form_submit_button("Reject")
            if approve or reject:
                _action(actor, report, "approve" if approve else "reject", note.strip() or None)
        elif actor.role == "member":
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


def _evidence_article(anchor: str, detail: str, passage: str) -> None:
    st.markdown(
        f'<article id="{anchor}" class="weekly-evidence" tabindex="-1">'
        f'<small>{escape(detail)}</small>'
        f'<p>{escape(passage)}</p></article>',
        unsafe_allow_html=True,
    )


def _evidence(items, anchors, content):
    st.markdown('<p class="ja-panel-title">Evidence</p>', unsafe_allow_html=True)
    if not items:
        with st.container(border=True):
            st.info("This version has no saved evidence.")
        return
    jira = [item for item in items if "issue_key" in item]
    docs = [item for item in items if "doc_id" in item]
    cited_refs = {ref.strip() for group in _CITATIONS.findall(content) for ref in group.split(",")}
    cited_docs = [item for item in docs if _evidence_ref(item) in cited_refs]
    reference_docs = [item for item in docs if _evidence_ref(item) not in cited_refs]
    with st.container(border=True):
        if jira:
            with st.expander(f"Jira · {len(jira)} issues", expanded=True):
                for item in jira:
                    ref = _evidence_ref(item)
                    label = ref
                    detail = item["status"]
                    if item["due_date"]:
                        detail += f' · Due {item["due_date"]}'
                    lines = [f'Status: {item["status"]}']
                    if item["due_date"]:
                        lines.append(f'Due {item["due_date"]}')
                    if item.get("blocker"):
                        lines.append(f'Blocker: {item["blocker"]}')
                    with st.expander(label, expanded=False):
                        _evidence_article(anchors[ref], detail, "\n".join(lines))
        if cited_docs:
            _document_group(cited_docs, anchors, "Nguồn tài liệu đã trích", expanded=True)
        if reference_docs:
            _document_group(reference_docs, anchors, "Tài liệu tham khảo", expanded=False)


def _document_group(items, anchors, title, *, expanded):
    by_doc = {}
    for item in items:
        by_doc.setdefault(item["doc_id"], []).append(item)
    with st.expander(f"{title} · {len(items)} đoạn", expanded=expanded):
        for doc_id, chunks in by_doc.items():
            with st.expander(f"{doc_id} · {len(chunks)} đoạn"):
                for item in chunks:
                    _evidence_article(
                        anchors[_evidence_ref(item)], f'Đoạn {item["chunk_index"]} · {item["source_path"]}',
                        item["passage"],
                    )


def _summary(current, version, number, events):
    with st.container(border=True):
        head, meta = st.columns([2, 1])
        with head:
            st.markdown(_status_badge(version["status"]), unsafe_allow_html=True)
            st.markdown(
                f'**{current["project_id"]} · Sprint {current["sprint_id"]}** · '
                f'{current["period_start"]} – {current["period_end"]} · **v{number}**'
            )
            submission = next((event for event in reversed(events)
                               if event["version"] == number and event["action"] == "submitted"), None)
            if submission:
                st.caption(f'Submitted by {submission["actor_id"]} · {submission["occurred_at"]}')
        missing = version["missing_sources"]
        issues = [item for item in version["evidence"] if "issue_key" in item]
        with meta:
            if "jira" not in missing and (issues or (current["generation_run_id"] and version["evidence"])):
                metrics = sprint_health_evidence(issues, date.fromisoformat(current["period_end"]))
                cards = st.columns(3)
                cards[0].metric("Issues", len(issues))
                cards[1].metric("Overdue", len(metrics["overdue"]))
                cards[2].metric("Blocked", len(metrics["blocked"]))
        if missing or not version["evidence"]:
            detail = ", ".join("project documents" if name == "rag" else "Jira" for name in missing)
            st.warning(f"Sending is blocked for this version. Missing evidence: {detail or 'no sources saved'}.")


def _report_list(actor, reports, panel_key):
    panel = st.session_state.get(panel_key)
    st.markdown('<p class="ja-panel-title">Reports</p>', unsafe_allow_html=True)
    panel_container = None
    label_keys = Counter(
        (report["sprint_id"], report["period_start"], report["period_end"]) for report in reports.values()
    )
    for report_id, report in reports.items():
        status = report["status"]
        actions = [("Review", "review", 1.25)]
        if actor.role == "pm" and status == "awaiting_review":
            actions.append(("Approve / Reject", "decide", 2))
        if status != "awaiting_review":
            actions.append(("Edit", "edit", 1))
        if actor.role == "pm":
            actions.append(("Delete", "delete", 1))
        elif status == "draft":
            actions.append(("Submit for review", "submit", 2))

        with st.container(key=f"weekly-report-row-{report_id}"):
            title, *buttons = st.columns(
                [4, *(width for _, _, width in actions)], gap="small", vertical_alignment="center",
            )
            with title:
                period = (report["sprint_id"], report["period_start"], report["period_end"])
                suffix = f" · #{escape(report_id[:8])}" if label_keys[period] > 1 else ""
                st.markdown(
                    f'<div class="weekly-list-heading"><strong>Sprint {report["sprint_id"]} · '
                    f'v{report["version"]}</strong>{_status_badge(status)}</div>'
                    f'<div class="weekly-list-period">{escape(report["period_start"])} – '
                    f'{escape(report["period_end"])}{suffix}</div>',
                    unsafe_allow_html=True,
                )
                if actor.role == "pm" and status == "draft":
                    st.caption("Submit for review before approval.")
            for column, (label, action, _) in zip(buttons, actions):
                selected = (report_id, action)
                is_primary = panel == selected or action == "decide" or (
                    actor.role == "member" and panel is None and action == "review"
                )
                column.button(
                    label, key=f"weekly_{action}_{report_id}", width="stretch",
                    type="primary" if is_primary else "secondary",
                    on_click=st.session_state.__setitem__, args=(panel_key, selected),
                )
            if panel and panel[0] == report_id:
                panel_container = st.container(key="weekly-report-detail")

    if panel_container is None:
        return None, None, None
    return panel[0], panel[1], panel_container


def render_weekly_report():
    controls = st.columns(2)
    project = controls[0].selectbox("Project", PROJECTS, index=1, key="weekly_project")
    role = controls[1].radio("Demo account", ["Member", "PM"], horizontal=True, key="weekly_role")
    actor = ReportActor(project, "pm" if role == "PM" else "member")

    if message := st.session_state.pop("weekly_report_feedback", None):
        st.success(message)

    if actor.role == "member":
        _generate(actor)
    available = _request("GET", "/reports", actor)
    if available is None:
        return

    panel_key = f"weekly_{actor.role}_panel_{project}"
    if actor.role == "pm":
        pending = [item for item in available if item["status"] == "awaiting_review"]
        scope_key = f"weekly_scope_{project}"
        if decided := st.session_state.pop(f"weekly_show_decision_{project}", None):
            st.session_state[scope_key] = "all"
            st.session_state[panel_key] = (decided, "review")
        review_scope = st.radio(
            "Reports to show", ["pending", "all"], key=scope_key, horizontal=True,
            format_func=lambda value: f"Pending review ({len(pending)})" if value == "pending" else "All reports",
        )
        available = pending if review_scope == "pending" else available
    if not available:
        st.info("No reports in this view." if actor.role == "pm" else "Generate a draft to start reviewing reports.")
        return

    reports = {item["report_id"]: item for item in available}
    selected, action, detail = _report_list(actor, reports, panel_key)
    if detail is not None:
        with detail:
            if action != "delete":
                st.button(
                    "Close", key="weekly_close_report_panel",
                    on_click=st.session_state.pop, args=(panel_key, None),
                )
            _show_report_action(actor, reports[selected], action)


def _show_report_action(actor, report, action):
    selected = report["report_id"]
    if action == "submit":
        if report["status"] != "draft":
            st.info("Only a draft can be submitted for review.")
            return
        with st.container(border=True):
            st.markdown(f'**Submit Sprint {report["sprint_id"]} · v{report["version"]} for PM review?**')
            st.caption(f'{report["period_start"]} – {report["period_end"]}')
            if st.button("Confirm submission", type="primary", key=f"weekly_confirm_submit_{selected}_{report['version']}"):
                _action(actor, report, "submit")
        return
    if action == "delete":
        _confirm_report_deletion(actor, report)
        return
    _report_detail(actor, selected, action)


def _confirm_report_deletion(actor, report):
    report_id = report["report_id"]
    version = report["version"]
    panel_key = f"weekly_pm_panel_{actor.project_id}"
    with st.container(key="weekly-delete-panel"):
        message, cancel, confirm = st.columns([5, 1.25, 1.75], gap="small", vertical_alignment="center")
        with message:
            st.markdown(f'**Delete Sprint {report["sprint_id"]} · v{version}?**')
            st.caption("The report will leave the list. Its audit history is retained.")
        cancel.button(
            "Cancel", key=f"weekly_cancel_delete_{report_id}", width="stretch",
            on_click=st.session_state.pop, args=(panel_key, None),
        )
        if confirm.button(
            "Delete report", key=f"weekly_delete_confirmed_{report_id}_{version}",
            type="primary", width="stretch",
        ):
            if _request("DELETE", f"/reports/{report_id}?version={version}", actor) is not None:
                st.session_state.pop(panel_key, None)
                _feedback("Report deleted.")


def _report_detail(actor, selected, action):
    history = _request("GET", f"/reports/{selected}/history", actor)
    if history is None:
        return

    current = history["report"]
    if action == "edit":
        if current["status"] == "awaiting_review":
            st.info("This version is waiting for a PM decision.")
        else:
            with st.container(border=True):
                st.markdown(f'**Edit Sprint {current["sprint_id"]} · v{current["version"]}**')
                _edit_report(actor, current)
        return
    versions = {item["version"]: item for item in history["versions"]}
    number = current["version"]
    if len(versions) > 1 and action != "decide":
        number = st.selectbox("Version", list(versions), format_func=lambda key: f"v{key}",
                              key=f'weekly_version_{selected}_{current["version"]}')
    version = versions[number]
    _summary(current, version, number, history["events"])

    if number == current["version"]:
        if action == "review":
            with st.expander("Regenerate with latest data"):
                st.caption("Reads Jira and indexed documents again. The new draft requires PM approval.")
                if st.button("Generate new version", key=f"weekly_regenerate_{selected}_{number}"):
                    with st.spinner("Refreshing Jira and project documents…"):
                        refreshed = _request("POST", f"/reports/{selected}/regenerate?version={number}", actor)
                    if refreshed is not None:
                        if actor.role == "pm":
                            st.session_state[f"weekly_show_decision_{actor.project_id}"] = selected
                        _feedback(f'New draft v{refreshed["version"]} generated.')
        sent = any(event["action"] == "sent" and event["version"] == number for event in history["events"])
        _review_controls(actor, current, sent, action)
        if actor.role == "pm" and number - 1 in versions:
            changes = unified_diff(
                versions[number - 1]["content"].splitlines(), version["content"].splitlines(),
                fromfile=f"v{number - 1}", tofile=f"v{number}", lineterm="",
            )
            with st.expander("Changes since previous version"):
                st.code("\n".join(changes), language="diff")

    anchors = {_evidence_ref(item): f"weekly-evidence-{i}" for i, item in enumerate(version["evidence"], 1)}
    article, sources = st.columns([3, 2], gap="large")
    with article:
        with st.container(key="weekly-report-panel"):
            st.markdown('<p class="ja-panel-title">Report</p>', unsafe_allow_html=True)
            issues = [item for item in version["evidence"] if "issue_key" in item]
            _render_report_body(version["content"], anchors, issues, date.fromisoformat(current["period_end"]))
    with sources:
        _evidence(version["evidence"], anchors, version["content"])

    with st.expander("Review history", expanded=bool(history["events"])):
        if history["events"]:
            with st.container(key="weekly-review-history"):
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
