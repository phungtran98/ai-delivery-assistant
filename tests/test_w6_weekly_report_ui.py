from pathlib import Path

import httpx
from streamlit.testing.v1 import AppTest

from app.ui.components import weekly_report

ROOT = Path(__file__).resolve().parents[1]
PENDING = "b0010000-0000-4000-8000-000000000001"
DRAFT = "b0020000-0000-4000-8000-000000000002"
SUMMARY = {
    "project_id": "BETA", "sprint_id": 12, "period_start": "2026-11-16",
    "period_end": "2026-11-20", "version": 1, "generation_run_id": "demo",
}


def test_citations_render_as_closed_source_toggles(monkeypatch):
    rendered = []
    monkeypatch.setattr(weekly_report.st, "markdown", lambda text, **opts: rendered.append((text, opts)))
    evidence = {
        "PM-04:0": {"doc_id": "PM-04", "chunk_index": 0, "source_path": "data/pm.txt", "passage": "<review note>"},
        "BETA-103": {"issue_key": "BETA-103", "status": "Blocked", "due_date": None, "blocker": "API contract."},
    }

    weekly_report._render_cited_text(
        "Risk [PM-04:0].\n\nBlocked. [BETA-103]\n\nUnknown [BETA-999].", evidence
    )

    assert [body for body, opts in rendered if not opts] == ["Risk.", "Blocked.", "Unknown [BETA-999]."]
    panels = [body for body, opts in rendered if opts.get("unsafe_allow_html")]
    assert len(panels) == 2
    assert '<details class="weekly-source">' in panels[0] and "PM-04:0" in panels[0]
    assert "&lt;review note&gt;" in panels[0] and "<review note>" not in panels[0]
    assert "BETA-103" in panels[1] and "Blocker: API contract." in panels[1]
    assert all("<details open" not in panel and ' open=' not in panel for panel in panels)


def test_report_distinguishes_done_status_from_completion_in_period(monkeypatch):
    rendered = []
    monkeypatch.setattr(weekly_report.st, "markdown", rendered.append)
    monkeypatch.setattr(weekly_report, "_evidence_toggles",
                        lambda items: rendered.append([item["issue_key"] for item in items]))
    issues = [
        {"issue_key": "BETA-101", "status": "Done"},
        {"issue_key": "BETA-103", "status": "Blocked"},
        {"issue_key": "BETA-106", "status": "Done"},
    ]
    evidence = {issue["issue_key"]: issue for issue in issues if issue["status"] == "Done"}

    weekly_report._render_report_body(
        "## Việc hoàn tất trong kỳ\n\n- Chưa đủ thông tin.",
        evidence,
    )

    assert rendered == [
        "#### Ticket đang ở trạng thái Done (2)",
        ["BETA-101", "BETA-106"],
        "#### Việc hoàn tất trong kỳ",
        "Jira chưa có ngày chuyển sang Done để xác định việc hoàn tất trong kỳ.",
    ]


def test_report_body_omits_duplicate_generated_metadata_but_preserves_report_notes(monkeypatch):
    rendered = []
    monkeypatch.setattr(weekly_report.st, "markdown", rendered.append)
    monkeypatch.setattr(weekly_report, "_evidence_toggles",
                        lambda items: rendered.append([item["issue_key"] for item in items]))
    weekly_report._render_report_body(
        "# Weekly Status Report — BETA, Sprint 12\n\n"
        "Reporting period: 2026-12-21 to 2026-12-25.\n\n"
        "## Sprint Snapshot\n\n"
        "Total issues: 1. Currently marked Done: 0. Overdue: 1. Blocked: 1. [BETA-103]\n\n"
        "## Blockers\n\n- Waiting for the API contract. [BETA-103]",
        {"BETA-103": {"issue_key": "BETA-103", "status": "Blocked"}},
    )
    assert rendered == [
        "#### Blockers",
        "- Waiting for the API contract.",
        ["BETA-103"],
    ]


def test_editor_displays_rejected_line_and_citation_ids_without_losing_edit(monkeypatch):
    def request(method, url, *, json, **kwargs):
        assert method == "PATCH" and json["version"] == 1
        assert json["content"] == "## Blockers\n\n- Waiting for the API contract."
        return httpx.Response(
            409, request=httpx.Request(method, url),
            json={"detail": "report_revision_evidence_mismatch"},
            headers={"X-Report-Revision-Reason": "missing_citation", "X-Report-Revision-Line": "3"},
        )

    monkeypatch.setattr(weekly_report, "demo_token", lambda actor: "test")
    monkeypatch.setattr(weekly_report.httpx, "request", request)
    app = AppTest.from_string('''
from app.ui.components.weekly_report import _edit_report

_edit_report(None, {
    "report_id": "test", "version": 1, "content": "## Blockers",
    "evidence": [{"issue_key": "BETA-103"}, {"doc_id": "PM-04", "chunk_index": 0}],
})
''').run()

    assert app.expander[0].label == "Saved citation IDs"
    assert app.expander[0].markdown[0].value == "`[BETA-103]` · `[PM-04:0]`"
    edited = "## Blockers\n\n- Waiting for the API contract."
    app.text_area[0].set_value(edited)
    app.button[0].click().run()
    assert not app.exception
    assert app.error[0].value.startswith("Line 3. Add a citation")
    assert app.code[0].value == "- Waiting for the API contract."
    assert app.text_area[0].value == edited


def test_pm_opens_pending_queue_and_can_approve_same_version(monkeypatch):
    pending = {**SUMMARY, "report_id": PENDING, "status": "awaiting_review"}
    draft = {**SUMMARY, "report_id": DRAFT, "status": "draft"}
    version = {
        **pending, "content": "## Sprint tại ngày chốt\n\n- Blocked. [BETA-103]\n\n- Risk. [PM-04:0]", "missing_sources": [],
        "evidence": [
            {"doc_id": "PM-04", "chunk_index": 0, "source_path": "data/pm.txt", "passage": "Vendor webhook risk."},
            {"issue_key": "BETA-103", "status": "Blocked", "due_date": "2026-11-17", "blocker": "API contract."},
            {"doc_id": "REQ-02", "chunk_index": 0, "source_path": "data/req.txt", "passage": "Reference material."},
        ],
    }
    actions = []
    deleted = []

    def api(method, path, actor, payload=None):
        if path == "/reports":
            return [draft] if deleted else [draft, pending]
        if path.endswith("/history"):
            assert path == f"/reports/{PENDING}/history"
            return {"report": {**pending, **version}, "versions": [version], "events": []}
        if method == "DELETE":
            assert actor.role == "pm"
            deleted.append(path)
            return {"action": "deleted"}
        assert path == f"/reports/{PENDING}/actions" and actor.role == "pm"
        actions.append(payload)
        pending["status"] = "approved"
        version["status"] = "approved"
        return {"report": pending}

    monkeypatch.setattr(weekly_report, "_request", api)
    app = AppTest.from_file(str(ROOT / "app/ui/streamlit_app.py")).run()
    # Set PM before mounting this tab so the first list request uses the review account.
    app.session_state["weekly_role"] = "PM"
    app.radio(key="workspace_page").set_value("Weekly Report").run()
    assert not app.exception, app.exception
    assert not any(button.key == f"weekly_review_{DRAFT}" for button in app.button)
    assert not any(button.label == "Generate draft" for button in app.button)
    assert not app.metric
    assert app.button(key=f"weekly_decide_{PENDING}").label == "Approve / Reject"
    app.button(key=f"weekly_decide_{PENDING}").click().run()
    assert not app.exception and not actions
    assert any(button.label == "Confirm rejection" for button in app.button)
    next(button for button in app.button if button.label == "Cancel").click().run()
    assert not actions
    assert not any(button.label == "Confirm approval" for button in app.button)
    app.button(key=f"weekly_review_{PENDING}").click().run()
    assert not app.exception, app.exception
    assert [card.value for card in app.metric] == ["1", "0", "1", "1"]
    labels = {panel.label for panel in app.expander}
    assert labels.isdisjoint({"More sources", "Regenerate with latest data"})
    assert not any(label.startswith("Jira details") for label in labels)
    evidence = [item.value for item in app.markdown if 'class="weekly-source-list"' in item.value]
    assert any("<summary><span>PM-04:0</span></summary>" in markup for markup in evidence)
    assert any("<summary><span>BETA-103</span></summary>" in markup for markup in evidence)
    assert not any("<summary><span>REQ-02:0</span></summary>" in markup for markup in evidence)
    assert all("weekly-evidence-panel" not in item.value for item in app.markdown)
    assert not app.table
    assert not any(button.label == "Send approved report (simulation)" for button in app.button)
    app.button(key="weekly_report_decision").click().run()
    approve = next(button for button in app.button if button.label == "Confirm approval")
    approve.click().run()
    assert not app.exception, app.exception
    assert actions == [{"version": 1, "action": "approve", "reason": None}]
    assert app.radio(key="weekly_scope_BETA").value == "all"
    assert app.session_state["weekly_pm_panel_BETA"] == (PENDING, "review")
    assert any(button.label == "Send approved report (simulation)" for button in app.button)
    assert any("weekly-status-approved" in item.value and "Approved" in item.value for item in app.markdown)
    assert app.button(key=f"weekly_review_{DRAFT}").label == "Review"
    assert not any(button.key == f"weekly_decide_{DRAFT}" for button in app.button)
    app.radio(key="weekly_role").set_value("Member").run()
    app.button(key=f"weekly_review_{PENDING}").click().run()
    assert not app.exception
    assert not any(button.label == "Send approved report (simulation)" for button in app.button)
    app.radio(key="weekly_role").set_value("PM").run()
    app.button(key=f"weekly_edit_{PENDING}").click().run()
    assert not app.exception and app.text_area
    assert not any(panel.label == "Regenerate with latest data" for panel in app.expander)
    app.button(key=f"weekly_delete_{PENDING}").click().run()
    assert not app.exception, app.exception
    delete_key = f"weekly_delete_confirmed_{PENDING}_1"
    assert not deleted
    app.button(key=f"weekly_cancel_delete_{PENDING}").click().run()
    assert not deleted
    assert not any(button.key == delete_key for button in app.button)
    app.button(key=f"weekly_delete_{PENDING}").click().run()
    app.button(key=delete_key).click().run()
    assert not app.exception, app.exception
    assert deleted == [f"/reports/{PENDING}?version=1"]
    assert not any(button.key == f"weekly_review_{PENDING}" for button in app.button)


def test_member_opens_only_the_selected_report_action(monkeypatch):
    draft = {**SUMMARY, "report_id": DRAFT, "status": "draft"}
    version = {**draft, "content": "Draft body", "missing_sources": [], "evidence": []}
    submitted = []

    def api(method, path, actor, payload=None):
        assert actor.role == "member"
        if path == "/reports":
            return [draft]
        if path == f"/reports/{DRAFT}/history":
            return {"report": {**version, **draft}, "versions": [{**version, **draft}], "events": []}
        assert method == "POST" and path == f"/reports/{DRAFT}/actions"
        submitted.append(payload)
        draft["status"] = "awaiting_review"
        return {"report": draft}

    monkeypatch.setattr(weekly_report, "_request", api)
    app = AppTest.from_file(str(ROOT / "app/ui/streamlit_app.py")).run()
    app.radio(key="workspace_page").set_value("Weekly Report").run()
    assert not app.exception
    assert any(button.label == "Generate draft" for button in app.button)
    assert not any(item.value == "Draft body" for item in app.markdown)
    app.button(key=f"weekly_review_{DRAFT}").click().run()
    assert not app.exception
    assert any(item.value == "Draft body" for item in app.markdown)
    assert not app.text_area
    assert not any(panel.label == "Regenerate with latest data" for panel in app.expander)
    app.button(key=f"weekly_edit_{DRAFT}").click().run()
    assert not app.exception
    assert app.text_area[0].value == "Draft body"
    assert any(panel.label == "Regenerate with latest data" for panel in app.expander)
    assert any(button.label == "Generate new version" for button in app.button)
    app.button(key=f"weekly_submit_{DRAFT}").click().run()
    assert not app.exception
    assert not submitted
    app.button(key=f"weekly_confirm_submit_{DRAFT}_1").click().run()
    assert not app.exception
    assert submitted == [{"version": 1, "action": "submit", "reason": None}]
    assert not any(button.key == f"weekly_edit_{DRAFT}" for button in app.button)
    assert not any(button.key == f"weekly_submit_{DRAFT}" for button in app.button)
