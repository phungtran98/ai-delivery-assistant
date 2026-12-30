"""W5 tools: header từ ngữ cảnh user, không từ tham số câu hỏi."""
import pytest
from fastapi.testclient import TestClient
from app.mock_jira import app
from app.agent import context, tools
from app.agent.errors import JiraRequestError


@pytest.fixture()
def jira_client():
    client = TestClient(app)
    tools.set_http_client(client)
    yield client
    tools.set_http_client(None)
    context.set_allowed_project(None)


def test_get_project_info_ok(jira_client):
    context.set_allowed_project("ALPHA")
    data = tools.get_project_info("ALPHA")
    assert data["project_key"] == "ALPHA"
    assert data["issue_count"] == 10


def test_get_sprint_issues_ok(jira_client):
    context.set_allowed_project("ALPHA")
    issues = tools.get_sprint_issues("ALPHA", 12)
    assert len(issues) == 10


def test_get_issue_details_ok(jira_client):
    context.set_allowed_project("ALPHA")
    issue = tools.get_issue_details("ALPHA-103")
    assert issue["issue_key"] == "ALPHA-103"
    assert issue["blocker"] == "Awaiting API contract"


def test_header_from_context_not_question(jira_client):
    """User ALPHA gọi project BETA → 403."""
    context.set_allowed_project("ALPHA")
    with pytest.raises(JiraRequestError) as ei:
        tools.get_sprint_issues("BETA", 12)
    assert ei.value.status_code == 403


def test_get_project_info_forbidden_other_project(jira_client):
    """User ALPHA gọi get_project_info(BETA) → 403."""
    context.set_allowed_project("ALPHA")
    with pytest.raises(JiraRequestError) as ei:
        tools.get_project_info("BETA")
    assert ei.value.status_code == 403


def test_get_issue_details_forbidden_other_project(jira_client):
    """User ALPHA gọi get_issue_details(BETA-*) → 403."""
    context.set_allowed_project("ALPHA")
    with pytest.raises(JiraRequestError) as ei:
        tools.get_issue_details("BETA-106")
    assert ei.value.status_code == 403


def test_force_transport_error_raises_connect_error(jira_client):
    """API Failure demo: giả lập lỗi đường truyền trước khi gọi Jira."""
    import httpx

    context.set_allowed_project("ALPHA")
    context.set_force_transport_error(True)
    try:
        with pytest.raises(httpx.ConnectError):
            tools.get_project_info("ALPHA")
    finally:
        context.set_force_transport_error(False)
