"""Map lỗi tool → thông báo an toàn gửi lại cho model."""
from __future__ import annotations

import httpx
from agents import RunContextWrapper

_STATUS_MSG = {
    400: "Bad request: check tool arguments (project_key / sprint_id / issue_key).",
    401: "Unauthorized: Jira authentication failed.",
    403: "Access denied: user is not allowed to access this project or issue.",
    404: "Not found: project, sprint, or issue does not exist.",
    429: "Rate limited by Jira. Ask the user to retry shortly.",
    500: "Jira server error. Ask the user to retry later.",
}


class JiraRequestError(Exception):
    def __init__(self, status_code: int):
        super().__init__(_STATUS_MSG[status_code])
        self.status_code = status_code


def http_status_from_exc(error: BaseException) -> int | None:
    if isinstance(error, JiraRequestError):
        return error.status_code
    response = getattr(error, "response", None)
    return getattr(response, "status_code", None)


def user_facing_tool_error(error: BaseException) -> str:
    """Thông báo an toàn cho UI / user — giọng tự nhiên, không lộ URL/nội bộ."""
    if isinstance(error, (httpx.TimeoutException, TimeoutError)):
        return (
            "Jira is taking too long to respond right now, "
            "so I couldn't finish that request. Please try again in a moment."
        )
    if isinstance(error, (httpx.ConnectError, httpx.NetworkError, ConnectionError)):
        return (
            "I couldn't reach Jira just now — the connection failed "
            "or the service isn't available. Please try again shortly."
        )
    status = http_status_from_exc(error)
    if status == 403:
        return (
            "I don't have access to that project or issue "
            "with the current allowed project setting."
        )
    if status == 404:
        return "I couldn't find that project or issue in Jira."
    if status is not None and status >= 500:
        return "Jira seems to be having a server problem. Please try again later."
    if status is not None:
        return "I couldn't retrieve that data from Jira. Please try again."
    return "Something went wrong while talking to Jira, so I couldn't complete that request."


def format_tool_error(_ctx: RunContextWrapper, error: Exception) -> str:
    """failure_error_function: model nhận message theo status, không nhận stack trace."""
    if isinstance(error, (httpx.TimeoutException, TimeoutError)):
        return (
            "Jira timed out. Tell the user naturally that the request "
            "could not finish and ask them to retry later; do not invent results."
        )
    if isinstance(error, (httpx.ConnectError, httpx.NetworkError, ConnectionError)):
        return (
            "Could not connect to Jira. Tell the user naturally that Jira "
            "was unreachable and ask them to retry; do not invent results."
        )

    status = http_status_from_exc(error)
    if status in _STATUS_MSG:
        return _STATUS_MSG[status]
    if status is not None and status >= 500:
        return _STATUS_MSG[500]
    if status is not None:
        return f"Jira HTTP {status}. Explain that data could not be retrieved; do not invent results."

    return (
        f"Tool failed ({type(error).__name__}). "
        "Explain that data could not be retrieved; do not invent results."
    )
