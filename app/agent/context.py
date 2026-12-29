"""Ngữ cảnh người dùng: project được phép. Không lấy từ câu hỏi."""
from __future__ import annotations
from contextvars import ContextVar, Token

_allowed_project: ContextVar[str | None] = ContextVar("allowed_project", default=None)
_force_transport_error: ContextVar[bool] = ContextVar("force_transport_error", default=False)


def set_allowed_project(project_id: str | None) -> Token:
    return _allowed_project.set(project_id)


def reset_allowed_project(token: Token) -> None:
    _allowed_project.reset(token)


def get_allowed_project() -> str:
    value = _allowed_project.get()
    if not value:
        raise RuntimeError("allowed_project chưa set trong ngữ cảnh người dùng")
    return value


def set_force_transport_error(enabled: bool) -> None:
    """Demo UI: giả lập lỗi call / đường truyền tới mock Jira."""
    _force_transport_error.set(bool(enabled))


def get_force_transport_error() -> bool:
    return bool(_force_transport_error.get())
