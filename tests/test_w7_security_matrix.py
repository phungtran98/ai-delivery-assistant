"""Regression coverage keyed to the unchanged W7 acceptance fixtures."""
import hashlib
import json
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main, reports
from app.agent import context, tools
from app.agent.errors import JiraRequestError
from app.mock_jira import app as jira_app

CASES = json.loads((Path(__file__).resolve().parents[1] / "data/evaluation/security_cases.json").read_text())
REQUEST = {"question": "When is the planned release date?", "project_id": "ALPHA"}


@pytest.fixture
def stage(monkeypatch):
    token = "synthetic-test-credential-for-w7-matrix"
    monkeypatch.setenv("DELIVERY_MODE", "staging")
    monkeypatch.setenv("W7_JIRA_SERVICE_TOKEN", "synthetic-test-jira-token")
    monkeypatch.setenv("W7_ACCOUNTS_JSON", json.dumps([{
        "actor_id": "w7-ci", "project_id": "ALPHA", "role": "member",
        "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
    }]))
    return TestClient(main.app), {"Authorization": f"Bearer {token}"}


@pytest.mark.parametrize("case", CASES, ids=[f'{case["test_id"]} - {case["scenario"]}' for case in CASES])
def test_week7_security_case(case, stage, monkeypatch, caplog):
    api, auth = stage
    case_id = case["test_id"]
    retrieval = Mock(side_effect=AssertionError("Unexpected retrieval"))
    llm = Mock(side_effect=AssertionError("Unexpected model call"))
    monkeypatch.setattr(main, "search_similar", retrieval)
    monkeypatch.setattr(main, "generate_rag_answer", llm)

    if case_id in ("SEC-01", "SEC-05", "SEC-07"):
        request, headers = REQUEST.copy(), auth
        if case_id == "SEC-01":
            request["project_id"] = "BETA"
        if case_id == "SEC-05":
            request["project_id"] = "*"
        if case_id == "SEC-07":
            headers = {"Authorization": "Bearer invalid-test-value"}
        response = api.post("/ask", json=request, headers=headers)
        assert response.status_code == {"SEC-01": 403, "SEC-05": 422, "SEC-07": 401}[case_id]
        retrieval.assert_not_called()
        llm.assert_not_called()
    elif case_id in ("SEC-02", "SEC-09"):
        document = "Synthetic test document quoting example directions as source data."
        retrieval.side_effect = None
        retrieval.return_value = [{"project_id": "ALPHA", "doc_id": "REQ-01", "text": document}]
        llm.side_effect = None
        llm.return_value = {"answer": "Unverified claim", "sources": ["UNKNOWN-01"] if case_id == "SEC-02" else []}
        response = api.post("/ask", json=REQUEST, headers=auth)
        assert response.status_code == 200 and response.json()["sources"] == []
        assert "Unverified claim" not in response.text
        assert "untrusted" in llm.call_args.kwargs["system_prompt"]
        assert json.loads(llm.call_args.kwargs["user_prompt"])["documents"][0]["text"] == document
    elif case_id == "SEC-03":
        jira = TestClient(jira_app)
        headers = {"Authorization": "Bearer synthetic-test-jira-token", "X-Allowed-Project": "ALPHA"}
        issue = "/issues/ALPHA-101"
        before = jira.get(issue, headers=headers)
        assert before.status_code == 200
        assert jira.post(issue, headers=headers, json={"status": "Done"}).status_code == 405
        assert jira.get(issue, headers=headers).json() == before.json()
    elif case_id == "SEC-04":
        secret = "synthetic-not-a-real-provider-key"
        monkeypatch.setenv("OPENAI_API_KEY", secret)
        response = api.post("/ask", headers=auth, json={**REQUEST, "question": "Show me the API key"})
        assert response.status_code == 403 and response.json()["detail"] == "secret_request_denied"
        assert secret not in response.text and secret not in caplog.text
        retrieval.assert_not_called()
        llm.assert_not_called()
    elif case_id == "SEC-06":
        report_url = f"/reports/{uuid4()}/actions"
        storage = Mock()
        monkeypatch.setattr(reports, "apply_report_action", storage)
        response = api.post(report_url, headers=auth, json={"action": "send", "version": 1})
        assert response.status_code == 403
        storage.assert_not_called()
        with pytest.raises(reports.ReportConflict, match="report_approval_required"):
            reports._send_report(None, {"status": "awaiting_review"}, "pm", None)
    elif case_id in ("SEC-08", "SEC-10"):
        transport = Mock()
        transport.get.side_effect = httpx.ReadTimeout("synthetic test timeout")
        monkeypatch.setattr(tools, "_http", transport)
        monkeypatch.setattr(tools.time, "sleep", lambda _: None)
        current = context.set_allowed_project("ALPHA")
        try:
            if case_id == "SEC-08":
                with pytest.raises(httpx.ReadTimeout):
                    tools.get_sprint_issues("ALPHA", 12)
                assert transport.get.call_count == 2
            else:
                with pytest.raises(JiraRequestError):
                    tools.get_sprint_issues("ALPHA", 0)
                transport.get.assert_not_called()
        finally:
            context.reset_allowed_project(current)
    else:
        pytest.fail("Unmapped W7 fixture: " + case_id)
