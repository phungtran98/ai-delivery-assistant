"""Streamlit workspace for creating and reviewing project reports."""
from collections import Counter
from datetime import date, timedelta
from typing import Any
from uuid import UUID
from difflib import unified_diff
from html import escape
import os
import re

import httpx
import streamlit as st

from app.agent.analyze import sprint_health_evidence
from app.report_auth import PROJECTS, ReportActor, demo_token
from app.report_evidence import is_sprint_totals_line

_STATUSES = {
    "draft": "Draft", "awaiting_review": "Pending review", "approved": "Approved", "rejected": "Rejected",
}
_TRAILING_CITATION = re.compile(r"\[([A-Z0-9,: -]+)\](\.?)\s*$")

_ERRORS = {
    "report_approval_required": "A PM must approve this version before it can be sent.",
    "report_evidence_incomplete": "Generate a draft with complete evidence before sending.",
    "report_sources_unverified": "Only server-generated drafts (with a generation run) can be sent. Use Generate or Regenerate.",
    "report_version_changed": "The report has a newer version. Reload it before continuing.",
    "report_invalid_transition": "The report has changed status. Reload it before continuing.",
    "report_under_review": "This version is waiting for a PM decision.",
    "report_revision_evidence_mismatch": "Cite saved evidence on each changed line and keep the calculated sprint totals.",
    "report_pm_required": "Only the PM account can approve, reject, send or delete reports.",
    "report_not_found": "This report is no longer available. Reload the report list.",
    "report_sources_unavailable": "The report sources are unavailable. Check Jira and the document index.",
    "report_refresh_sources_incomplete": "Refresh requires both Jira and indexed documents. The current version was kept.",
}
_REVISION_ERRORS = {
    "sprint_totals": "Keep the system-calculated sprint metrics unchanged.",
    "missing_citation": "Add a citation from this version's saved sources at the end of the edited line.",
    "unknown_citation": "The edited line cites evidence outside this version.",
    "unsupported_fact": "The date, issue key or status in the edited line does not match the cited evidence.",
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
                message = f"Line {line}. {message}"
            st.error(message)
            content = (payload or {}).get("content", "")
            lines = content.splitlines()
            if line and line.isdecimal() and 1 <= int(line) <= len(lines):
                st.code(lines[int(line) - 1], language=None)
            return None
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


def _render_report_body(content: str, evidence: dict[str, dict]) -> None:
    issues = [item for item in evidence.values() if "issue_key" in item]
    blocks = re.split(r"(?m)^## ", content.strip())
    preamble = re.sub(
        r"^# (?:Weekly Status Report|Báo cáo tuần) — [^\n]+\n\s*"
        r"(?:Reporting period|Kỳ báo cáo):[^\n]+",
        "",
        blocks.pop(0),
        count=1,
    ).strip()
    if preamble:
        _render_cited_text(preamble, evidence)

    for block in blocks:
        if not block.strip():
            continue
        title, _, body = block.strip().partition("\n")
        if title in ("Sprint Snapshot", "Sprint tại ngày chốt"):
            body = "\n".join(line for line in body.splitlines() if not is_sprint_totals_line(line.strip()))
            if not body.strip():
                continue
        if title == "Việc hoàn tất trong kỳ" and issues:
            done = [issue["issue_key"] for issue in issues if issue["status"] == "Done"]
            if done:
                st.markdown(f"#### Ticket đang ở trạng thái Done ({len(done)})")
                _render_cited_text(f"[{', '.join(done)}]", evidence)
            if body.strip() == "- Chưa đủ thông tin.":
                body = "Jira chưa có ngày chuyển sang Done để xác định việc hoàn tất trong kỳ."
        st.markdown(f"#### {title}")
        if body.strip():
            _render_cited_text(body.strip(), evidence)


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
    refs = list(dict.fromkeys(_evidence_ref(item) for item in report["evidence"]))
    with st.form(key):
        content = st.text_area("Draft text", value=report["content"], height=320, key=f"{key}_text")
        if refs:
            st.caption(f"End each new or edited statement with a source that supports it, for example `[{refs[0]}]`.")
            with st.expander("Saved citation IDs"):
                st.markdown(" · ".join(f"`[{ref}]`" for ref in refs))
        save = st.form_submit_button("Save revision")
    if save:
        response = _request("PATCH", f'/reports/{report["report_id"]}', actor, {
            "version": report["version"], "content": content,
        })
        if response is not None:
            _feedback(f'Report saved as v{response["version"]}.')


def _regenerate_report(actor, report):
    report_id, version = report["report_id"], report["version"]
    with st.expander("Regenerate with latest data"):
        st.caption("Fetch Jira and indexed documents again to create a new draft for PM review.")
        if st.button("Generate new version", key=f"weekly_regenerate_{report_id}_{version}"):
            with st.spinner("Refreshing Jira and project documents…"):
                refreshed = _request("POST", f"/reports/{report_id}/regenerate?version={version}", actor)
            if refreshed is not None:
                st.session_state[f"weekly_member_panel_{actor.project_id}"] = (report_id, "review")
                _feedback(f'New draft v{refreshed["version"]} generated.')


def _dialog_report_caption(report):
    st.caption(
        f'{report["project_id"]} · Sprint {report["sprint_id"]} · v{report["version"]}  \n'
        f'{report["period_start"]} – {report["period_end"]}'
    )


@st.dialog("Submit for review")
def _confirm_submission(actor, report):
    _dialog_report_caption(report)
    st.write("Submit this version to the PM? Editing is paused while it is under review.")
    rid, ver = report["report_id"], report["version"]
    cancel, confirm = st.columns(2)
    if cancel.button("Cancel", key=f"weekly_confirm_cancel_{rid}_{ver}"):
        st.rerun()
    if confirm.button("Confirm submission", type="primary", key=f"weekly_confirm_submit_{rid}_{ver}"):
        _action(actor, report, "submit")


@st.dialog("Approve / Reject")
def _confirm_decision(actor, report):
    _dialog_report_caption(report)
    note = st.text_input(
        "Review note (optional)", placeholder="Explain the decision or what needs revision",
        key=f'weekly_decision_note_{report["report_id"]}_{report["version"]}',
    )
    rid, ver = report["report_id"], report["version"]
    cancel, reject, approve = st.columns([1, 1.6, 1.6])
    if cancel.button("Cancel", key=f"weekly_decision_cancel_{rid}_{ver}"):
        st.rerun()
    if reject.button("Confirm rejection", key=f"weekly_decision_reject_{rid}_{ver}"):
        _action(actor, report, "reject", note.strip() or None)
    if approve.button("Confirm approval", type="primary", key=f"weekly_decision_approve_{rid}_{ver}"):
        _action(actor, report, "approve", note.strip() or None)


def _review_controls(actor, report, sent):
    status = report["status"]
    if status == "draft" and actor.role == "pm":
        if st.button("Submit for review", type="primary"):
            _confirm_submission(actor, report)
    elif status == "awaiting_review":
        if actor.role == "member":
            st.info("Waiting for a PM decision.")
        elif st.button("Approve / Reject", type="primary", key="weekly_report_decision"):
            _confirm_decision(actor, report)
    elif status == "approved":
        complete = not report["missing_sources"] and bool(report["evidence"])
        if sent:
            st.success("Simulated send recorded for this version.")
        elif actor.role == "pm" and complete:
            if st.button("Send approved report (simulation)", type="primary"):
                _action(actor, report, "send")


def _evidence_ref(item):
    return f'{item["doc_id"]}:{item["chunk_index"]}' if "doc_id" in item else item["issue_key"]


def _render_cited_text(content: str, evidence: dict[str, dict]) -> None:
    pending = []
    for line in content.splitlines():
        match = _TRAILING_CITATION.search(line)
        refs = [ref.strip() for ref in match[1].split(",")] if match else []
        if not refs or not all(ref in evidence for ref in refs):
            pending.append(line)
            continue

        statement = line[:match.start()].rstrip()
        if statement:
            period = match[2] if not statement.endswith((".", "!", "?", ":", ";")) else ""
            pending.append(statement + period)
        if markdown := "\n".join(pending).strip():
            st.markdown(markdown)
        pending.clear()
        unique_refs = list(dict.fromkeys(refs))
        _evidence_toggles([evidence[ref] for ref in unique_refs])

    if markdown := "\n".join(pending).strip():
        st.markdown(markdown)


def _evidence_toggles(items: list[dict]) -> None:
    if not items:
        return

    disclosures = []
    for item in items:
        ref = _evidence_ref(item)
        heading = "Document excerpt" if "doc_id" in item else "Jira issue"
        if "doc_id" in item:
            detail = item["source_path"]
            passage = item["passage"]
        else:
            detail = item["status"]
            passage = "\n".join([
                f'Due date: {item["due_date"] or "—"}',
                f'Blocker: {item["blocker"] or "—"}',
            ])
        excerpt = escape(passage).replace("\n", "&#10;")
        disclosures.append(
            '<details class="weekly-source">'
            f'<summary><span>{escape(ref)}</span></summary>'
            f'<div class="weekly-source-body"><small>{heading} · {escape(detail)}</small>'
            f'<p>{excerpt}</p></div></details>'
        )
    st.markdown('<div class="weekly-source-list">' + "".join(disclosures) + "</div>", unsafe_allow_html=True)


def _summary(current, version, number, events):
    with st.container(border=True):
        st.markdown(_status_badge(version["status"]), unsafe_allow_html=True)
        st.subheader(f'{current["project_id"]} · Sprint {current["sprint_id"]}')
        st.caption(f'{current["period_start"]} – {current["period_end"]} · v{number}')
        st.caption(f'Report ID: `{current["report_id"]}`')
        if current.get("generation_run_id"):
            st.caption(f'Generation run: `{current["generation_run_id"]}` · trace: '
                       f'`report_run={current["generation_run_id"]}`')
        submission = next((event for event in reversed(events)
                           if event["version"] == number and event["action"] == "submitted"), None)
        if submission:
            st.caption(f'Submitted by {submission["actor_id"]} · {submission["occurred_at"]}')
        missing = version["missing_sources"]
        issues = [item for item in version["evidence"] if "issue_key" in item]
        if "jira" not in missing and (issues or (current["generation_run_id"] and version["evidence"])):
            metrics = sprint_health_evidence(issues, date.fromisoformat(current["period_end"]))
            cards = st.columns(4)
            cards[0].metric("Issues", len(issues))
            cards[1].metric("Done", sum(issue["status"] == "Done" for issue in issues))
            cards[2].metric("Overdue", len(metrics["overdue"]))
            cards[3].metric("Blocked", len(metrics["blocked"]))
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
                dup = label_keys[period] > 1
                id_label = f'#{escape(report_id[:8])}' + (" · duplicate period" if dup else "")
                st.markdown(
                    f'<div class="weekly-list-heading"><strong>Sprint {report["sprint_id"]} · '
                    f'v{report["version"]}</strong>{_status_badge(status)}</div>'
                    f'<div class="weekly-list-period">{escape(report["period_start"])} – '
                    f'{escape(report["period_end"])}</div>'
                    f'<div class="weekly-list-period weekly-report-id" title="{escape(report_id)}">'
                    f'Report ID {id_label}</div>',
                    unsafe_allow_html=True,
                )
                if actor.role == "pm" and status == "draft":
                    st.caption("Submit for review before approval.")
            for column, (label, action, _) in zip(buttons, actions):
                selected = (report_id, action)
                is_primary = panel == selected or action == "decide" or (
                    actor.role == "member" and panel is None and action == "review"
                )
                style = "primary" if is_primary else "secondary"
                key = f"weekly_{action}_{report_id}"
                if action in ("submit", "decide"):
                    if column.button(label, key=key, width="stretch", type=style):
                        dialog = _confirm_submission if action == "submit" else _confirm_decision
                        dialog(actor, report)
                else:
                    column.button(
                        label, key=key, width="stretch", type=style,
                        on_click=st.session_state.__setitem__, args=(panel_key, selected),
                    )
            if panel and panel[0] == report_id:
                panel_container = st.container(key="weekly-report-detail")

    if panel_container is None:
        return None, None, None
    return panel[0], panel[1], panel_container


def _admin_resolve_report_id(actor, query: str) -> str | None:
    api = os.environ.get("DELIVERY_API_URL", "http://127.0.0.1:8000").rstrip("/")
    try:
        response = httpx.get(
            f"{api}/reports/lookup",
            params={"query": query},
            headers={"Authorization": f"Bearer {demo_token(actor)}"},
            timeout=60.0,
        )
        response.raise_for_status()
        return response.json()["report_id"]
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            st.error("No report matches that ID or prefix.")
            return None
        if exc.response.status_code == 409:
            detail = exc.response.json().get("detail", {})
            candidates = detail.get("candidates", []) if isinstance(detail, dict) else []
            if candidates:
                st.session_state["weekly_admin_candidates"] = candidates
                st.warning("Several reports share this prefix. Pick one below.")
            else:
                st.error("Several reports match. Use a longer prefix or the full UUID.")
            return None
        st.error(f"Lookup failed (HTTP {exc.response.status_code}).")
    except httpx.RequestError:
        st.error("The Delivery Assistant API is unavailable.")
    return None


def _render_pipeline_trace(pipeline: dict | None):
    if pipeline is None:
        return
    steps = pipeline.get("pipeline_steps") or []
    lines = pipeline.get("pipeline_lines") or []
    if run_id := pipeline.get("generation_run_id"):
        st.caption(f"Generation run: `{run_id}` · source: `logs/ask.log`")
    step_names = [item["step"] for item in steps]
    picked = st.selectbox(
        "Filter step", ["All", *step_names], key="weekly_pipeline_step_filter",
    )
    shown = steps if picked == "All" else [item for item in steps if item["step"] == picked]
    if shown:
        st.table([
            {
                "Step": item["step"],
                "Outcome": item.get("outcome") or "—",
                "Attempt": item.get("attempt") if item.get("attempt") is not None else "—",
                "Duration (ms)": (
                    f'{item["duration_ms"]:.0f}' if item.get("duration_ms") is not None else "—"
                ),
                "Detail": item.get("detail") or "—",
            }
            for item in shown
        ])
    elif not lines:
        st.caption(
            "No pipeline steps in logs/ask.log for this generation run. "
            "Generate the draft again while the API is running."
        )
    raw = lines if picked == "All" else [line for line in lines if f"step={picked}" in line]
    if raw:
        with st.expander("Raw log lines", expanded=False):
            st.code("\n".join(raw), language=None)


def _admin_audit(actor):
    st.markdown('<p class="ja-panel-title">Admin · audit by report ID</p>', unsafe_allow_html=True)
    st.caption(
        f"Signed in as `{actor.actor_id}`. Lookup works across projects. "
        "Paste a full UUID or the short prefix from the report list (e.g. `1ceda3ef`)."
    )
    report_id = st.text_input(
        "Report ID or prefix", key="weekly_admin_report_id", placeholder="full UUID or #prefix",
    )
    load = st.button("Load audit log", type="primary", key="weekly_admin_load")
    target = (report_id or "").strip()
    if load:
        if len(target) < 4:
            st.error("Enter at least 4 characters.")
            return
        resolved = _admin_resolve_report_id(actor, target)
        if resolved:
            st.session_state["weekly_admin_loaded_id"] = resolved
            st.session_state.pop("weekly_admin_candidates", None)
    candidates = st.session_state.get("weekly_admin_candidates")
    if candidates:
        picked = st.selectbox("Matching reports", candidates, key="weekly_admin_pick")
        if st.button("Load selected report", key="weekly_admin_load_picked"):
            st.session_state["weekly_admin_loaded_id"] = picked
            st.session_state.pop("weekly_admin_candidates", None)
            st.rerun()
    loaded = st.session_state.get("weekly_admin_loaded_id")
    if not loaded:
        st.info("Paste a report ID and load, then open Pipeline or History.")
        return
    st.caption(f"Loaded report `{loaded}`")
    history = _request("GET", f"/reports/{loaded}/history", actor)
    if history is None:
        return
    pipeline = _request("GET", f"/reports/{loaded}/pipeline-log", actor)
    tab_pipeline, tab_history = st.tabs(["Pipeline", "History"])
    with tab_pipeline:
        _render_pipeline_trace(pipeline)
    with tab_history:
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
        hist_log = (pipeline or {}).get("history_lines") or []
        if hist_log:
            st.code("\n".join(hist_log), language=None)
        elif not history["events"]:
            st.caption("No history for this report yet.")


def render_weekly_report():
    controls = st.columns(2)
    project = controls[0].selectbox("Project", PROJECTS, index=1, key="weekly_project")
    role = controls[1].radio("Demo account", ["Member", "PM", "Admin"], horizontal=True, key="weekly_role")
    role_value = {"Member": "member", "PM": "pm", "Admin": "admin"}[role]
    actor = ReportActor(project, role_value)

    if message := st.session_state.pop("weekly_report_feedback", None):
        st.success(message)

    if actor.role == "admin":
        _admin_audit(actor)
        return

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
    if action == "delete":
        _confirm_report_deletion(actor, report)
        return
    _report_detail(actor, report["report_id"], action)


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
                if actor.role == "member":
                    _regenerate_report(actor, current)
        return
    versions = {item["version"]: item for item in history["versions"]}
    number = current["version"]
    if len(versions) > 1:
        number = st.selectbox("Version", list(versions), format_func=lambda key: f"v{key}",
                              key=f'weekly_version_{selected}_{current["version"]}')
    version = versions[number]
    _summary(current, version, number, history["events"])

    if number == current["version"] and actor.role != "admin":
        sent = any(event["action"] == "sent" and event["version"] == number for event in history["events"])
        _review_controls(actor, current, sent)
        if actor.role == "pm" and number - 1 in versions:
            changes = unified_diff(
                versions[number - 1]["content"].splitlines(), version["content"].splitlines(),
                fromfile=f"v{number - 1}", tofile=f"v{number}", lineterm="",
            )
            with st.expander("Changes since previous version"):
                st.code("\n".join(changes), language="diff")

    evidence = {_evidence_ref(item): item for item in version["evidence"]}
    with st.container(key="weekly-report-panel"):
        _render_report_body(version["content"], evidence)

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
