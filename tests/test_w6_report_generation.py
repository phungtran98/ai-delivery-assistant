import json
from datetime import datetime, timezone
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app import report_workflow as workflow, reports
from app.agent.context import get_allowed_project
from app.main import app
from app.report_auth import ReportActor, demo_token
from app.schemas import ReportResponse, ReportSections

client = TestClient(app)
SCOPE = {
    "project_id": "ALPHA", "sprint_id": 12,
    "period_start": "2026-12-14", "period_end": "2026-12-18",
}
def headers(project="ALPHA"):
    return {"Authorization": f"Bearer {demo_token(ReportActor(project, 'member'))}"}
DOC = {
    "doc_id": "REQ-01", "project_id": "ALPHA", "chunk_index": 0,
    "source_path": "data/documents/REQ-01_alpha_scope_and_acceptance.md",
    "text": "Planned release: 2026-12-10",
}
ISSUE = {
    "issue_key": "ALPHA-103", "project_id": "ALPHA", "sprint_id": 12,
    "status": "Blocked", "due_date": "2026-11-17", "blocker": "Awaiting API contract",
}


@pytest.fixture
def workflow_io(monkeypatch):
    monkeypatch.setenv("W6_REPORT_DEMO_SECRET", "w6-unit-test")
    def search(query, project, top_k=5, *, timeout=None):
        assert project == "ALPHA"
        return [DOC]

    def sprint(project, sprint_id):
        assert get_allowed_project() == project == "ALPHA"
        assert sprint_id == 12
        return [ISSUE]

    stored = {}

    def save(draft, *, run_id, actor_id, missing_sources=()):
        assert actor_id == "alpha-member"
        now = datetime.now(timezone.utc)
        report = ReportResponse(
            **draft.model_dump(), report_id=uuid4(), status="draft", created_at=now,
            updated_at=now, generation_run_id=run_id, missing_sources=list(missing_sources),
        )
        stored[report.report_id, report.project_id] = report
        return report

    monkeypatch.setattr(workflow, "search_similar", search)
    monkeypatch.setattr(workflow.jira, "get_sprint_issues", sprint)
    monkeypatch.setattr(reports, "save_draft", save)
    monkeypatch.setattr(reports, "find_report", lambda report_id, project: stored.get((report_id, project)))
    return stored


def _sections(ref):
    return ReportSections(
        progress=[{"text": "Planned release: 2026-12-10.", "refs": [ref]}],
        completed=[], blockers=[], risks=[], next_actions=[], missing_facts=[],
    )


def test_generate_saves_both_sources_and_jira_counts(workflow_io, monkeypatch):
    other_chunk = {**DOC, "chunk_index": 1, "text": "Separate background information."}
    monkeypatch.setattr(workflow, "search_similar", lambda *args, **kwargs: [DOC, other_chunk])

    def draft(prompt, context):
        evidence = json.loads(context)["evidence"]
        assert [item["ref"] for item in evidence] == ["REQ-01:0", "REQ-01:1", "ALPHA-103"]
        return _sections("REQ-01:0")

    monkeypatch.setattr(workflow, "generate_report_sections", draft)

    response = client.post("/reports/generate", json=SCOPE, headers=headers())
    assert response.status_code == 201
    draft = response.json()
    assert draft["status"] == "draft"
    assert draft["missing_sources"] == []
    assert draft["generation_run_id"]
    assert draft["sources"] == ["REQ-01", "ALPHA-103"]
    assert draft["evidence"][0]["passage"] == DOC["text"]
    assert draft["evidence"][1]["passage"] == other_chunk["text"]
    assert "[REQ-01:1]" not in draft["content"]
    assert "# Weekly Status Report — ALPHA, Sprint 12" in draft["content"]
    assert "Overdue: 1. Blocked: 1." in draft["content"]
    assert client.get(f'/reports/{draft["report_id"]}', headers=headers()).json() == draft


def test_generated_report_keeps_current_done_separate_from_work_completed_in_period(workflow_io, monkeypatch):
    done = {**ISSUE, "issue_key": "ALPHA-101", "status": "Done", "blocker": None}
    monkeypatch.setattr(workflow.jira, "get_sprint_issues", lambda *args: [ISSUE, done])
    monkeypatch.setattr(workflow, "generate_report_sections", lambda prompt, context: _sections("REQ-01:0"))

    response = client.post("/reports/generate", json=SCOPE, headers=headers())
    assert response.status_code == 201
    content = response.json()["content"]
    assert "Total issues: 2. Currently marked Done: 1. Overdue: 1. Blocked: 1." in content
    assert "## Issues Currently Marked Done\n\n[ALPHA-101]" in content
    assert "## Completed During the Reporting Period\n\n- Completion during the reporting period could not be verified." in content



def test_regenerate_uses_updated_sources_and_preserves_approval_if_incomplete(workflow_io, monkeypatch):
    monkeypatch.setattr(workflow, "generate_report_sections", lambda prompt, context: _sections("REQ-01:0"))
    response = client.post("/reports/generate", json=SCOPE, headers=headers())
    assert response.status_code == 201
    report_id = response.json()["report_id"]
    old = next(iter(workflow_io.values())).model_copy(update={"status": "approved"})
    workflow_io[old.report_id, old.project_id] = old
    saved = []

    def save(current, draft, *, actor_id, run_id):
        assert current == old and actor_id == "alpha-member"
        saved.append(draft)
        return current.model_copy(update={**dict(draft), "status": "draft", "version": 2, "generation_run_id": run_id})

    monkeypatch.setattr(reports, "save_regenerated_draft", save)
    url = f"/reports/{report_id}/regenerate"
    assert client.post(url, params={"version": 1}, headers=headers("BETA")).status_code == 404
    assert client.post(url, params={"version": 2}, headers=headers()).status_code == 409
    monkeypatch.setattr(workflow, "search_similar", lambda *args, **kwargs: [])
    assert client.post(url, params={"version": 1}, headers=headers()).status_code == 503
    assert not saved

    updated_doc = {**DOC, "text": DOC["text"] + ". API contract confirmed."}
    monkeypatch.setattr(workflow, "search_similar", lambda *args, **kwargs: [updated_doc])
    response = client.post(url, params={"version": 1}, headers=headers())
    assert response.status_code == 200
    assert response.json()["report_id"] == report_id
    assert response.json()["version"] == 2 and response.json()["status"] == "draft"
    assert saved[0].evidence[0].passage == updated_doc["text"]
    assert old.status == "approved" and old.evidence[0].passage == DOC["text"]


def test_jira_timeout_retries_and_saves_explicit_partial_draft(workflow_io, monkeypatch):
    attempts = []

    def timeout(project, sprint_id):
        attempts.append(project)
        raise httpx.ReadTimeout("test timeout")

    monkeypatch.setattr(workflow.jira, "get_sprint_issues", timeout)
    monkeypatch.setattr(workflow, "generate_report_sections", lambda prompt, context: _sections("REQ-01:0"))
    response = client.post("/reports/generate", json=SCOPE, headers=headers())
    assert response.status_code == 201
    assert attempts == ["ALPHA", "ALPHA"]
    draft = response.json()
    assert draft["missing_sources"] == ["jira"]
    assert draft["sources"] == ["REQ-01"]
    assert "**Missing sources:** Jira" in draft["content"]
    assert "## Sprint Snapshot" not in draft["content"]


def test_rag_failure_saves_only_jira_evidence(workflow_io, monkeypatch):
    def unavailable(*args, **kwargs):
        raise RuntimeError("test database failure")

    def draft(prompt, context):
        assert json.loads(context)["missing_sources"] == ["rag"]
        return ReportSections(
            progress=[], completed=[], risks=[], next_actions=[], missing_facts=[],
            blockers=[{"text": "The issue is waiting for the API contract.", "refs": ["ALPHA-103"]}],
        )

    monkeypatch.setattr(workflow, "search_similar", unavailable)
    monkeypatch.setattr(workflow, "generate_report_sections", draft)
    response = client.post("/reports/generate", json=SCOPE, headers=headers())
    assert response.status_code == 201
    assert response.json()["missing_sources"] == ["rag"]
    assert response.json()["evidence"][0]["issue_key"] == "ALPHA-103"


def test_unknown_model_citation_retried_without_persisting(workflow_io, monkeypatch):
    attempts = []

    def draft(prompt, context):
        attempts.append(1)
        return _sections("BETA-999")

    monkeypatch.setattr(workflow, "generate_report_sections", draft)
    response = client.post("/reports/generate", json=SCOPE, headers=headers())
    assert response.status_code == 502
    assert response.json()["detail"]["error"] == "bad_output"
    assert len(attempts) == 2
    assert not workflow_io


def test_partial_draft_falls_back_to_jira_when_model_output_is_invalid(workflow_io, monkeypatch):
    monkeypatch.setattr(workflow, "search_similar", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(workflow, "generate_report_sections", lambda *_: _sections("ALPHA-103"))
    response = client.post("/reports/generate", json=SCOPE, headers=headers())
    assert response.status_code == 201
    report = response.json()
    assert report["missing_sources"] == ["rag"]
    assert report["sources"] == ["ALPHA-103"]
    assert "The report narrative is unavailable." in report["content"]
    assert "Mốc release" not in report["content"]


@pytest.mark.parametrize(("text", "ref"), [
    ("Mốc release là 2026-12-11.", "REQ-01:0"),
    ("ALPHA-999 is waiting for the API.", "ALPHA-103"),
    ("ALPHA-103 is marked Done.", "ALPHA-103"),
])
def test_known_citation_does_not_validate_unsupported_facts(workflow_io, monkeypatch, text, ref):
    sections = ReportSections(progress=[
        {"text": "Planned release: 2026-12-10.", "refs": ["REQ-01:0"]},
        {"text": text, "refs": [ref]},
    ], completed=[], blockers=[], risks=[], next_actions=[], missing_facts=[])
    monkeypatch.setattr(workflow, "generate_report_sections", lambda *_: sections)
    response = client.post("/reports/generate", json=SCOPE, headers=headers())
    assert response.status_code == 502
    assert not workflow_io


def test_denied_project_does_not_read_sources(workflow_io, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Sources must not be accessed for an unauthorized project")

    monkeypatch.setattr(workflow, "search_similar", unexpected)
    monkeypatch.setattr(workflow.jira, "get_sprint_issues", unexpected)
    response = client.post("/reports/generate", json=SCOPE, headers=headers("BETA"))
    assert response.status_code == 403
    assert not workflow_io


def test_no_evidence_does_not_call_model_or_persist(workflow_io, monkeypatch):
    monkeypatch.setattr(workflow, "search_similar", lambda *args, **kwargs: [])
    monkeypatch.setattr(workflow.jira, "get_sprint_issues", lambda *args, **kwargs: [])

    def unexpected(*args):
        pytest.fail("The model must not be called without evidence")

    monkeypatch.setattr(workflow, "generate_report_sections", unexpected)
    response = client.post("/reports/generate", json=SCOPE, headers=headers())
    assert response.status_code == 503
    assert response.json()["detail"]["error"] == "report_sources_unavailable"
    assert not workflow_io
