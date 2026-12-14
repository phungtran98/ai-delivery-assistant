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


def http_status_from_exc(error: BaseException) -> int | None:
    response = getattr(error, "response", None)
    return getattr(response, "status_code", None)


def format_tool_error(_ctx: RunContextWrapper, error: Exception) -> str:
    """failure_error_function: model nhận message theo status, không nhận stack trace."""
    if isinstance(error, (httpx.TimeoutException, TimeoutError)):
        return "Timeout waiting for Jira. Ask the user to retry later."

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
