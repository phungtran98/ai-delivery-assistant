"""3 tool Jira read-only. Header X-Allowed-Project lấy từ ngữ cảnh user."""
from __future__ import annotations
import os
import re
import time
from contextlib import nullcontext
from typing import Any, Protocol
import httpx
from app.agent.context import get_allowed_project, get_force_transport_error
from app.agent.errors import JiraRequestError
from app.agent.schemas import ISSUE_KEY_PATTERN
from app.report_auth import PROJECTS, local_demo_enabled
from app.telemetry import record

ATTEMPTS = 2


class _HttpClient(Protocol):
    def get(self, path: str, headers: dict[str, str] | None = None) -> Any: ...


_http: _HttpClient | None = None


def set_http_client(client: _HttpClient | None) -> None:
    """Test inject TestClient; production để None → gọi :8001."""
    global _http
    _http = client


def _client():
    if _http is not None:
        return nullcontext(_http)
    return httpx.Client(base_url=os.environ.get("MOCK_JIRA_URL", "http://127.0.0.1:8001"), timeout=5.0)


def _headers() -> dict[str, str]:
    headers = {"X-Allowed-Project": get_allowed_project()}
    if not local_demo_enabled() and (token := os.environ.get("W7_JIRA_SERVICE_TOKEN")):
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _require_project(project_key: str) -> None:
    if project_key not in PROJECTS:
        raise JiraRequestError(404)
    if project_key != get_allowed_project():
        raise JiraRequestError(403)


def _get(path: str, operation: str):
    if get_force_transport_error():
        # Demo "API Failure": lỗi call / đường truyền (không lộ URL nội bộ ra UI).
        raise httpx.ConnectError("Connection to Jira failed")
    with _client() as client:
        for attempt in range(1, ATTEMPTS + 1):
            start = time.perf_counter()
            status = None
            try:
                response = client.get(path, headers=_headers())
                status = response.status_code
                response.raise_for_status()
                data = response.json()
            except (httpx.HTTPError, ValueError) as exc:
                record("jira_read", tool=operation, attempt=attempt, status=status,
                       duration_ms=round((time.perf_counter() - start) * 1000, 1), outcome=type(exc).__name__)
                retryable = (
                    isinstance(exc, (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError))
                    or status in (408, 429, 500, 502, 503, 504)
                )
                if not retryable or attempt == ATTEMPTS:
                    raise
                time.sleep(0.2)
            else:
                record("jira_read", tool=operation, attempt=attempt, status=status,
                       duration_ms=round((time.perf_counter() - start) * 1000, 1), outcome="ok")
                return data


def get_project_info(project_key: str) -> dict:
    _require_project(project_key)
    data = _get(f"/projects/{project_key}", "get_project_info")
    if not isinstance(data, dict) or data.get("project_key") != project_key:
        raise ValueError("jira_project_mismatch")
    return data


def get_sprint_issues(project_key: str, sprint_id: int) -> list:
    _require_project(project_key)
    if type(sprint_id) is not int or not 1 <= sprint_id <= 2_147_483_647:
        raise JiraRequestError(400)
    data = _get(f"/projects/{project_key}/sprints/{sprint_id}/issues", "get_sprint_issues")
    if not isinstance(data, list) or any(
        not isinstance(issue, dict) or issue.get("project_id") != project_key or issue.get("sprint_id") != sprint_id
        for issue in data
    ):
        raise ValueError("jira_sprint_mismatch")
    return data


def get_issue_details(issue_key: str) -> dict:
    if not isinstance(issue_key, str) or not re.fullmatch(ISSUE_KEY_PATTERN, issue_key):
        raise JiraRequestError(400)
    project_key = issue_key.split("-", 1)[0]
    _require_project(project_key)
    data = _get(f"/issues/{issue_key}", "get_issue_details")
    if not isinstance(data, dict) or data.get("project_id") != project_key or data.get("issue_key") != issue_key:
        raise ValueError("jira_issue_mismatch")
    return data
