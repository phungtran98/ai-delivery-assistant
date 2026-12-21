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
        **pending, "content": "Risk [PM-04:0]. Blocked [BETA-103].", "missing_sources": [],
        "evidence": [
            {"doc_id": "PM-04", "chunk_index": 0, "source_path": "data/pm.txt", "passage": "Vendor webhook risk."},
            {"issue_key": "BETA-103", "status": "Blocked", "due_date": "2026-11-17", "blocker": "API contract."},
        ],
    }
    actions = []

    def api(method, path, actor, payload=None):
        if path == "/reports":
            return [draft, pending]
        if path.endswith("/history"):
            assert path == f"/reports/{PENDING}/history"
            return {"report": {**pending, **version}, "versions": [version], "events": []}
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
    assert app.selectbox(key="weekly_selected_BETA").value == PENDING
    assert len(app.selectbox(key="weekly_selected_BETA").options) == 1
    assert not any(button.label == "Generate draft" for button in app.button)
    assert [card.value for card in app.metric] == ["1", "1", "1"]
    approve = next(button for button in app.button if button.label == "Approve")
    approve.click().run()
    assert not app.exception, app.exception
    assert actions == [{"version": 1, "action": "approve", "reason": None}]
    assert app.radio(key="weekly_scope_BETA").value == "all"
    assert app.selectbox(key="weekly_selected_BETA").value == PENDING
