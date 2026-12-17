"""3 tool Jira read-only. Header X-Allowed-Project lấy từ ngữ cảnh user."""
from __future__ import annotations
import os
from typing import Any, Protocol
import httpx
from app.agent.context import get_allowed_project, get_force_transport_error

MOCK_JIRA_URL = os.environ.get("MOCK_JIRA_URL", "http://127.0.0.1:8001")


class _HttpClient(Protocol):
    def get(self, path: str, headers: dict[str, str] | None = None) -> Any: ...


_http: _HttpClient | None = None


def set_http_client(client: _HttpClient | None) -> None:
    """Test inject TestClient; production để None → gọi :8001."""
    global _http
    _http = client


def _client() -> _HttpClient:
    if _http is not None:
        return _http
    return httpx.Client(base_url=MOCK_JIRA_URL, timeout=10.0)


def _headers() -> dict[str, str]:
    return {"X-Allowed-Project": get_allowed_project()}


def _get(path: str):
    if get_force_transport_error():
        # Demo "API Failure": lỗi call / đường truyền (không lộ URL nội bộ ra UI).
        raise httpx.ConnectError("Connection to Jira failed")
    r = _client().get(path, headers=_headers())
    r.raise_for_status()
    return r.json()


def get_project_info(project_key: str) -> dict:
    return _get(f"/projects/{project_key}")


def get_sprint_issues(project_key: str, sprint_id: int) -> list:
    return _get(f"/projects/{project_key}/sprints/{sprint_id}/issues")


def get_issue_details(issue_key: str) -> dict:
    return _get(f"/issues/{issue_key}")
