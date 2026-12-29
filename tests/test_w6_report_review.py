from datetime import date, datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from app import report_logs, reports
from app.main import app
from app.report_auth import ReportActor, demo_token
from app.schemas import ReportHistory, ReportResponse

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


def test_member_cannot_send_through_api(monkeypatch):
    monkeypatch.setenv("W6_REPORT_DEMO_SECRET", "local-review-test-key")

    def unexpected(*args):
        raise AssertionError("Member send reached storage")

    monkeypatch.setattr(reports, "apply_report_action", unexpected)
    response = client.post(
        f"/reports/{uuid4()}/actions", json={"version": 1, "action": "send"}, headers=_headers("member"),
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "report_pm_required"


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


def test_admin_lookup_requires_admin_role(monkeypatch):
    monkeypatch.setenv("W6_REPORT_DEMO_SECRET", "local-review-test-key")

    def unexpected(*args):
        raise AssertionError("lookup reached storage for non-admin")

    monkeypatch.setattr(reports, "resolve_report_lookup", unexpected)
    assert client.get("/reports/lookup", params={"query": "1ceda3ef"}, headers=_headers("member")).status_code == 403


def test_admin_lookup_prefix(monkeypatch):
    monkeypatch.setenv("W6_REPORT_DEMO_SECRET", "local-review-test-key")
    report_id = uuid4()

    def resolve(query, projects):
        assert query == "1ceda3ef"
        assert set(projects) == {"ALPHA", "BETA", "GAMMA"}
        return report_id, "prefix"

    monkeypatch.setattr(reports, "resolve_report_lookup", resolve)
    response = client.get("/reports/lookup", params={"query": "1ceda3ef"}, headers=_headers("admin"))
    assert response.status_code == 200
    body = response.json()
    assert body["report_id"] == str(report_id)
    assert body["matched_by"] == "prefix"


def test_admin_pipeline_log_reads_file(monkeypatch, tmp_path):
    monkeypatch.setenv("W6_REPORT_DEMO_SECRET", "local-review-test-key")
    report_id = uuid4()
    run_id = uuid4()
    log_file = tmp_path / "ask.log"
    log_file.write_text(
        f"INFO report_run={run_id} step=rag attempt=1 outcome=ok duration_ms=10\n"
        f"INFO report_id={report_id} actor=beta-admin action=history outcome=ok\n"
        f"INFO report_id={report_id} actor=beta-member action=submit outcome=ok\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(report_logs, "_LOG", log_file)

    def history(got_id, projects):
        assert got_id == report_id
        assert "BETA" in projects
        stamp = datetime(2026, 1, 1, tzinfo=timezone.utc)
        return ReportHistory(
            report=ReportResponse(
                report_id=report_id,
                project_id="BETA",
                sprint_id=12,
                period_start=date(2026, 11, 16),
                period_end=date(2026, 11, 20),
                content="Draft",
                sources=[],
                evidence=[],
                status="draft",
                version=1,
                created_at=stamp,
                updated_at=stamp,
                generation_run_id=run_id,
                missing_sources=[],
            ),
            versions=[],
            events=[],
        )

    monkeypatch.setattr(reports, "report_history_by_id", history)
    response = client.get(f"/reports/{report_id}/pipeline-log", headers=_headers("admin"))
    assert response.status_code == 200
    body = response.json()
    assert body["generation_run_id"] == str(run_id)
    assert len(body["pipeline_lines"]) == 1
    assert "step=rag" in body["pipeline_lines"][0]
    assert body["pipeline_steps"][0]["step"] == "rag"
    assert body["pipeline_steps"][0]["outcome"] == "ok"
    assert len(body["history_lines"]) == 1
    assert "action=submit" in body["history_lines"][0]


def test_admin_reads_history_cross_project(monkeypatch):
    monkeypatch.setenv("W6_REPORT_DEMO_SECRET", "local-review-test-key")
    report_id = uuid4()

    def lookup(got_id, projects):
        assert got_id == report_id
        assert "ALPHA" in projects
        return {
            "report": {
                "report_id": str(report_id),
                "project_id": "ALPHA",
                "sprint_id": 12,
                "period_start": "2026-11-16",
                "period_end": "2026-11-20",
                "content": "Draft",
                "sources": [],
                "evidence": [],
                "status": "draft",
                "version": 1,
                "created_at": "2026-01-01T00:00:00Z",
                "updated_at": "2026-01-01T00:00:00Z",
                "generation_run_id": None,
                "missing_sources": [],
            },
            "versions": [],
            "events": [],
        }

    def scoped(*args):
        raise AssertionError("Admin should not use project-scoped history")

    monkeypatch.setattr(reports, "report_history_by_id", lookup)
    monkeypatch.setattr(reports, "report_history", scoped)
    response = client.get(f"/reports/{report_id}/history", headers=_headers("admin", "BETA"))
    assert response.status_code == 200
    assert response.json()["report"]["project_id"] == "ALPHA"


def test_stale_versions_are_exposed_as_conflicts(monkeypatch):
    monkeypatch.setenv("W6_REPORT_DEMO_SECRET", "local-review-test-key")

    def conflict(*args):
        raise reports.ReportConflict("report_version_changed")

    monkeypatch.setattr(reports, "edit_report", conflict)
    response = client.patch(f"/reports/{uuid4()}", json={"version": 1, "content": "Next draft"},
                            headers=_headers("member"))
    assert response.status_code == 409
    assert response.json()["detail"] == "report_version_changed"
