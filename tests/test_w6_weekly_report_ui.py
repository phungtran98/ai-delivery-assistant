from pathlib import Path

from streamlit.testing.v1 import AppTest

from app.ui.components import weekly_report

ROOT = Path(__file__).resolve().parents[1]
PENDING = "b0010000-0000-4000-8000-000000000001"
DRAFT = "b0020000-0000-4000-8000-000000000002"
SUMMARY = {
    "project_id": "BETA", "sprint_id": 12, "period_start": "2026-11-16",
    "period_end": "2026-11-20", "version": 1, "generation_run_id": "demo",
}


def test_link_evidence_resolves_only_saved_refs():
    anchors = {"PM-04:0": "weekly-evidence-1", "BETA-103": "weekly-evidence-2"}
    linked = weekly_report._link_evidence(
        "Risk [PM-04:0]. Blocked [BETA-103]. Unknown [BETA-999].", anchors
    )
    assert "[PM-04:0](#weekly-evidence-1)" in linked
    assert "[BETA-103](#weekly-evidence-2)" in linked
    assert "[BETA-999]" in linked and "[BETA-999](" not in linked


def test_pm_opens_pending_queue_and_can_approve_same_version(monkeypatch):
    pending = {**SUMMARY, "report_id": PENDING, "status": "awaiting_review"}
    draft = {**SUMMARY, "report_id": DRAFT, "status": "draft"}
    version = {
        **pending, "content": "## Sprint tại ngày chốt\n\nBlocked [BETA-103]. Risk [PM-04:0].", "missing_sources": [],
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
    assert not app.exception, app.exception
    assert [card.value for card in app.metric] == ["1", "1", "1"]
    assert {"Nguồn tài liệu đã trích · 1 đoạn", "Tài liệu tham khảo · 1 đoạn"} <= {
        panel.label for panel in app.expander
    }
    assert app.table[0].value.to_dict("records") == [
        {"Issue": "[BETA-103](#weekly-evidence-2)", "Trạng thái": "Blocked", "Hạn": "2026-11-17",
         "Quá hạn": "Có", "Bị chặn": "Có"},
    ]
    approve = next(button for button in app.button if button.label == "Approve")
    approve.click().run()
    assert not app.exception, app.exception
    assert actions == [{"version": 1, "action": "approve", "reason": None}]
    assert app.radio(key="weekly_scope_BETA").value == "all"
    assert app.session_state["weekly_pm_panel_BETA"] == (PENDING, "review")
    assert app.button(key=f"weekly_review_{DRAFT}").label == "Review"
    assert not any(button.key == f"weekly_decide_{DRAFT}" for button in app.button)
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
    app.button(key=f"weekly_edit_{DRAFT}").click().run()
    assert not app.exception
    assert app.text_area[0].value == "Draft body"
    app.button(key=f"weekly_submit_{DRAFT}").click().run()
    assert not app.exception
    assert not app.text_area and not submitted
    app.button(key=f"weekly_confirm_submit_{DRAFT}_1").click().run()
    assert not app.exception
    assert submitted == [{"version": 1, "action": "submit", "reason": None}]
    assert not any(button.key == f"weekly_edit_{DRAFT}" for button in app.button)
    assert not any(button.key == f"weekly_submit_{DRAFT}" for button in app.button)
