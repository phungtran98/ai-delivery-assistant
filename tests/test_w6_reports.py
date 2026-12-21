from datetime import datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from app.main import app
from app import reports
from app.report_auth import ReportActor, demo_token
from app.schemas import ReportResponse


client = TestClient(app)
def headers(project):
    return {"Authorization": f"Bearer {demo_token(ReportActor(project, 'member'))}"}


@pytest.fixture(autouse=True)
def demo_secret(monkeypatch):
    monkeypatch.setenv("W6_REPORT_DEMO_SECRET", "w6-unit-test")


DRAFT = {
    "project_id": "ALPHA",
    "sprint_id": 12,
    "period_start": "2026-12-14",
    "period_end": "2026-12-18",
    "content": "Planned release was 2026-12-10, according to REQ-01.",
    "sources": ["REQ-01"],
}


EVIDENCE = [
    {
        "doc_id": "REQ-01",
        "chunk_index": 0,
        "source_path": "data/documents/REQ-01_alpha_scope_and_acceptance.md",
        "passage": "Planned release: 2026-12-10",
    },
    {
        "issue_key": "ALPHA-103",
        "status": "Blocked",
        "due_date": "2026-11-17",
        "blocker": "Awaiting API contract",
    },
]


@pytest.mark.parametrize("evidence", [None, EVIDENCE], ids=["without-evidence", "with-evidence"])
def test_create_and_read_report_with_project_scope(monkeypatch, evidence):
    saved = {}

    def save_draft(request, *, actor_id):
        assert actor_id == "alpha-member"
        now = datetime.now(timezone.utc)
        record = ReportResponse(
            **request.model_dump(),
            report_id=uuid4(),
            status="draft",
            created_at=now,
            updated_at=now,
        )
        saved[record.report_id, record.project_id] = record
        return record

    def find_report(report_id, project_id):
        return saved.get((report_id, project_id))

    monkeypatch.setattr(reports, "save_draft", save_draft)
    monkeypatch.setattr(reports, "find_report", find_report)

    payload = DRAFT if evidence is None else {**DRAFT, "evidence": evidence}
    created = client.post("/reports", json=payload, headers=headers("ALPHA"))
    assert created.status_code == 201
    report = created.json()
    assert report["status"] == "draft"
    assert report["content"] == DRAFT["content"]
    assert report["sources"] == DRAFT["sources"]
    assert report["updated_at"] == report["created_at"]
    assert report["evidence"] == (evidence or [])

    url = f'/reports/{report["report_id"]}'
    reread = client.get(url, headers=headers("ALPHA"))
    assert reread.status_code == 200
    assert reread.json() == report
    assert client.get(url, headers=headers("BETA")).status_code == 404
    assert client.get(url, headers={"X-Allowed-Project": "ALPHA"}).status_code == 401


@pytest.mark.parametrize(("override", "project", "expected"), [
    ({}, "BETA", 403),
    ({"period_end": "2026-12-13"}, "ALPHA", 422),
    ({"status": "approved"}, "ALPHA", 422),
    ({"updated_at": "2026-12-18T12:00:00Z"}, "ALPHA", 422),
    ({"evidence": [{"doc_id": "REQ-01", "chunk_index": 0}]}, "ALPHA", 422),
])
def test_reject_report_before_storage(monkeypatch, override, project, expected):
    def unexpected_save(*args, **kwargs):
        pytest.fail("Rejected requests must not save reports")

    monkeypatch.setattr(reports, "save_draft", unexpected_save)
    response = client.post("/reports", json={**DRAFT, **override}, headers=headers(project))
    assert response.status_code == expected
