from uuid import uuid4

from fastapi.testclient import TestClient

from app import reports
from app.main import app
from app.report_auth import ReportActor, demo_token

client = TestClient(app)


def _headers(role, project="BETA"):
    return {"Authorization": f"Bearer {demo_token(ReportActor(project, role))}"}


def test_role_header_cannot_authorize_review(monkeypatch):
    monkeypatch.setenv("W6_REPORT_DEMO_SECRET", "local-review-test-key")
    report_url = f"/reports/{uuid4()}/actions"

    def unexpected(*args):
        raise AssertionError("Unauthorized request reached storage")

    monkeypatch.setattr(reports, "apply_report_action", unexpected)
    approval = {"version": 1, "action": "approve"}
    assert client.post(report_url, json=approval, headers={"X-Role": "pm"}).status_code == 401
    assert client.post(report_url, json=approval, headers=_headers("member")).status_code == 403
    token = _headers("member")["Authorization"].replace("beta-member", "beta-pm")
    assert client.post(report_url, json=approval, headers={"Authorization": token}).status_code == 401


def test_review_scope_comes_from_verified_identity(monkeypatch):
    monkeypatch.setenv("W6_REPORT_DEMO_SECRET", "local-review-test-key")
    report_id = uuid4()

    def apply(got_id, project, actor_id, action):
        assert got_id == report_id
        assert (project, actor_id, action.version) == ("ALPHA", "alpha-pm", 2)
        raise reports.ReportNotFound()

    monkeypatch.setattr(reports, "apply_report_action", apply)
    response = client.post(
        f"/reports/{report_id}/actions", json={"version": 2, "action": "approve"},
        headers={**_headers("pm", "ALPHA"), "X-Allowed-Project": "BETA"},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "report_not_found"


def test_stale_versions_are_exposed_as_conflicts(monkeypatch):
    monkeypatch.setenv("W6_REPORT_DEMO_SECRET", "local-review-test-key")

    def conflict(*args):
        raise reports.ReportConflict("report_version_changed")

    monkeypatch.setattr(reports, "edit_report", conflict)
    response = client.patch(f"/reports/{uuid4()}", json={"version": 1, "content": "Next draft"},
                            headers=_headers("member"))
    assert response.status_code == 409
    assert response.json()["detail"] == "report_version_changed"
