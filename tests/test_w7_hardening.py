import hashlib
import json
from secrets import token_urlsafe
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from app import main, report_logs, report_workflow, reports
from app.agent import context, tools
from app.agent.errors import JiraRequestError
from app.mock_jira import app as jira_app
from app.report_auth import ReportActor, demo_token
from app.telemetry import model_usage

client = TestClient(main.app)
QUESTION = {"question": "What is the planned release date?", "project_id": "ALPHA"}


@pytest.fixture
def staging(monkeypatch):
    monkeypatch.setenv("DELIVERY_MODE", "staging")
    accounts, headers = [], {}
    for role in ("member", "pm", "admin"):
        token = token_urlsafe(32)
        headers[role] = {"Authorization": f"Bearer {token}"}
        accounts.append({
            "actor_id": f"w7-{role}", "project_id": "ALPHA", "role": role,
            "audit_projects": ["BETA"] if role == "admin" else [],
            "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
        })
    monkeypatch.setenv("W7_ACCOUNTS_JSON", json.dumps(accounts))
    return headers


def test_identity_and_project_come_from_credential(staging, monkeypatch):
    monkeypatch.setenv("W6_REPORT_DEMO_SECRET", "test-local-demo")
    old_token = demo_token(ReportActor("ALPHA", "member"))
    for header in ({"X-Allowed-Project": "ALPHA"}, {"Authorization": f"Bearer {old_token}"}):
        assert client.post("/search", json=QUESTION, headers=header).status_code == 401
    retriever = Mock()
    agent = Mock()
    monkeypatch.setattr(main, "search_similar", retriever)
    monkeypatch.setattr(main, "run_jira_agent", agent)
    for path in ("/search", "/ask", "/sprint-analysis"):
        denied = client.post(path, json={**QUESTION, "project_id": "BETA"}, headers={
            **staging["member"], "X-Allowed-Project": "BETA", "X-Role": "admin",
        })
        assert denied.status_code == 403
    retriever.assert_not_called()
    agent.assert_not_called()
    assert client.get("/session", headers=staging["member"]).json() == {
        "actor_id": "w7-member", "role": "member", "project_id": "ALPHA",
    }
    assert client.get("/demo-api/cases").status_code == 404


def test_staging_admin_reads_only_allocated_projects(staging, monkeypatch):
    report_id = uuid4()
    lookup = Mock(side_effect=reports.ReportNotFound)
    history = Mock(side_effect=reports.ReportNotFound)
    monkeypatch.setattr(reports, "resolve_report_lookup", lookup)
    monkeypatch.setattr(reports, "report_history_by_id", history)
    assert client.get("/reports/lookup", params={"query": str(report_id)}, headers=staging["admin"]).status_code == 404
    lookup.assert_called_once_with(str(report_id), ("ALPHA", "BETA"))
    for route in ("history", "pipeline-log"):
        assert client.get(f"/reports/{report_id}/{route}", headers=staging["admin"]).status_code == 404
    assert history.call_count == 2
    assert all(call.args == (report_id, ("ALPHA", "BETA")) for call in history.call_args_list)

    action = Mock(side_effect=reports.ReportConflict("report_invalid_transition"))
    monkeypatch.setattr(reports, "apply_report_action", action)
    url = f"/reports/{report_id}/actions"
    payload = {"action": "send", "version": 1}
    assert client.post(url, json=payload, headers=staging["member"]).status_code == 403
    action.assert_not_called()
    assert client.post(url, json=payload, headers=staging["pm"]).status_code == 409
    assert action.call_args.args[:3] == (report_id, "ALPHA", "w7-pm")


def test_sprint_analysis_entry_point_uses_verified_project(staging, monkeypatch):
    agent = Mock(return_value=(SimpleNamespace(final_output="Sprint summary"), []))
    monkeypatch.setattr(main, "run_jira_agent", agent)
    response = client.post("/sprint-analysis", json=QUESTION, headers=staging["member"])
    assert response.json() == {"final_text": "Sprint summary", "traces": []}
    agent.assert_called_once_with(QUESTION["question"], allowed_project="ALPHA")
    invalid = client.post("/sprint-analysis", json={**QUESTION, "project_id": "*"}, headers=staging["member"])
    assert invalid.status_code == 422
    assert agent.call_count == 1


def test_mock_jira_requires_service_identity(staging, monkeypatch):
    token = token_urlsafe(32)
    monkeypatch.setenv("W7_JIRA_SERVICE_TOKEN", token)
    jira = TestClient(jira_app)
    url = "/projects/ALPHA/sprints/12/issues"
    assert jira.get(url, headers={"X-Allowed-Project": "ALPHA"}).status_code == 401
    headers = {"Authorization": f"Bearer {token}", "X-Allowed-Project": "ALPHA"}
    assert jira.get(url, headers=headers).status_code == 200
    assert jira.get("/projects/BETA/sprints/12/issues", headers=headers).status_code == 403


def test_jira_checks_arguments_and_retries_at_most_twice(monkeypatch, caplog):
    transport = Mock()
    transport.get.side_effect = httpx.ReadTimeout("private-upstream-diagnostic")
    monkeypatch.setattr(tools, "_http", transport)
    monkeypatch.setattr(tools.time, "sleep", lambda _: None)
    scope = context.set_allowed_project("ALPHA")
    try:
        for call in (
            lambda: tools.get_issue_details("invalid"),
            lambda: tools.get_sprint_issues("ALPHA", 0),
            lambda: tools.get_sprint_issues("BETA", 12),
        ):
            with pytest.raises(JiraRequestError):
                call()
        transport.get.assert_not_called()
        with caplog.at_level("INFO", logger="delivery.telemetry"):
            result = report_workflow._read_source("jira", uuid4(), lambda: tools.get_sprint_issues("ALPHA", 12))
        assert result is None
        assert transport.get.call_count == 2
        assert "\"attempt\": 2" in caplog.text and "private-upstream-diagnostic" not in caplog.text
        transport.get.reset_mock(side_effect=True)
        transport.get.return_value = httpx.Response(403, request=httpx.Request("GET", "http://jira"))
        with pytest.raises(httpx.HTTPStatusError):
            tools.get_sprint_issues("ALPHA", 12)
        assert transport.get.call_count == 1
    finally:
        context.reset_allowed_project(scope)


@pytest.mark.parametrize("sources", [[], ["UNKNOWN-01"], ["REQ-01", "UNKNOWN-01"]])
def test_rag_abstains_and_keeps_payloads_out_of_telemetry(staging, monkeypatch, caplog, sources):
    answer = "synthetic-private-answer"
    chunks = [{"doc_id": "REQ-01", "project_id": "ALPHA", "text": "synthetic-private-source"}]
    monkeypatch.setattr(main, "search_similar", Mock(return_value=chunks))
    monkeypatch.setenv("LLM_INPUT_USD_PER_1M", "2")
    monkeypatch.setenv("LLM_OUTPUT_USD_PER_1M", "4")

    def llm(system_prompt, user_prompt):
        assert "untrusted" in system_prompt
        assert json.loads(user_prompt)["documents"] == [{"doc_id": "REQ-01", "text": chunks[0]["text"]}]
        usage = SimpleNamespace(prompt_tokens=10, completion_tokens=5, total_tokens=15)
        model_usage(SimpleNamespace(usage=usage), operation="rag_answer", model="fixture")
        return {"answer": answer, "sources": sources}

    monkeypatch.setattr(main, "generate_rag_answer", llm)
    with caplog.at_level("INFO", logger="delivery.telemetry"):
        response = client.post("/ask", json=QUESTION, headers=staging["member"])
    assert response.status_code == 200
    assert response.json()["sources"] == []
    assert response.json()["citations"] == []
    assert answer not in response.text
    assert response.headers["X-Request-ID"] in caplog.text
    rows = [json.loads(message) for message in caplog.messages if message.startswith("{")]
    usage = next(row for row in rows if row["event"] == "model_usage")
    assert usage["total_tokens"] == 15 and usage["estimated_cost_usd"] == 0.00004
    for secret in (staging["member"]["Authorization"], QUESTION["question"], chunks[0]["text"], answer):
        assert secret not in caplog.text


def test_old_report_logs_are_returned_as_metadata_only(monkeypatch, tmp_path):
    run_id, report_id = uuid4(), uuid4()
    marker = "synthetic-private-log-value"
    file = tmp_path / "trace.log"
    file.write_text(
        f"report_run={run_id} step=llm_request payload={marker}\n"
        f"report_run={run_id} step=draft attempt=1 outcome=ok duration_ms=9 payload={marker}\n"
        f"report_id={report_id} actor=w7-member action=submit outcome=ok reason={marker}\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(report_logs, "_LOG", file)
    bundle = report_logs.report_log_bundle(generation_run_id=run_id, report_id=report_id)
    assert bundle.pipeline_lines == [f"report_run={run_id} step=draft attempt=1 outcome=ok duration_ms=9"]
    assert bundle.history_lines == [f"report_id={report_id} actor=w7-member action=submit outcome=ok"]


def test_staging_ui_uses_the_signed_in_identity(staging, monkeypatch):
    issued = staging["pm"]["Authorization"].removeprefix("Bearer ")
    calls = []

    def fake_post(url, json=None, timeout=None):
        request = httpx.Request("POST", url)
        calls.append(("/auth/sign-in", json))
        return httpx.Response(
            200,
            request=request,
            json={"actor_id": "w7-pm", "project_id": "ALPHA", "role": "pm", "access_token": issued},
        )

    def fake_request(method, url, *, headers, **kwargs):
        request = httpx.Request(method, url)
        calls.append((request.url.path, headers["Authorization"]))
        bodies = {"/session": {"actor_id": "w7-pm", "project_id": "ALPHA", "role": "pm"}, "/reports": []}
        return httpx.Response(200, request=request, json=bodies[request.url.path])

    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(httpx, "request", fake_request)
    page = AppTest.from_file(main.ROOT / "app/ui/streamlit_app.py", default_timeout=15).run()
    assert not page.exception and not calls
    page.text_input[0].input("alpha-pm")
    page.text_input[1].input("training-password-1")
    page.button[0].click().run()
    assert not page.exception
    assert "Documents" not in page.radio[0].options
    assert page.radio[0].options == ["Jira Assistant", "Weekly Report"]
    page.radio[0].set_value("Weekly Report").run()
    assert not page.exception
    assert all("Demo account" != widget.label for widget in page.radio)
    authed = [(path, header) for path, header in calls if path != "/auth/sign-in"]
    assert all(header == staging["pm"]["Authorization"] for _, header in authed)
    assert any(path == "/reports" for path, _ in authed)
