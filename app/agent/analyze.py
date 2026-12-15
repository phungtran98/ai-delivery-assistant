"""Overdue/blocked bằng Python (deterministic). LLM không tính các flag này."""
from __future__ import annotations
from datetime import date

_EVIDENCE_FIELDS = ("issue_key", "status", "due_date", "blocker")


def overdue_issue_keys(issues: list[dict], as_of: date) -> list[str]:
    """due_date < as_of và status != Done."""
    out: list[str] = []
    for i in issues:
        due = i.get("due_date")
        if not due:
            continue
        if date.fromisoformat(due) < as_of and i.get("status") != "Done":
            out.append(i["issue_key"])
    return out


def blocked_issue_keys(issues: list[dict]) -> list[str]:
    """blocker truthy / non-empty."""
    return [i["issue_key"] for i in issues if i.get("blocker")]


def _validate_issues_as_of(issues: object, as_of: object) -> None:
    if not isinstance(as_of, date):
        raise TypeError("as_of must be datetime.date")
    if not isinstance(issues, list):
        raise TypeError("issues must be a list")
    for idx, item in enumerate(issues):
        if not isinstance(item, dict):
            raise TypeError(f"issues[{idx}] must be a dict")
        if not item.get("issue_key"):
            raise ValueError(f"issues[{idx}] missing issue_key")


def _rows(issues: list[dict], keys: list[str]) -> list[dict]:
    by_key = {i["issue_key"]: i for i in issues}
    return [{f: by_key[k].get(f) for f in _EVIDENCE_FIELDS} for k in keys]


def sprint_health_evidence(issues: list[dict], as_of: date) -> dict:
    """Evidence đóng: overdue/blocked đã tính bằng Python; LLM chỉ được dùng set này."""
    _validate_issues_as_of(issues, as_of)
    overdue = overdue_issue_keys(issues, as_of)
    blocked = blocked_issue_keys(issues)
    return {
        "as_of": as_of.isoformat(),
        "overdue": _rows(issues, overdue),
        "blocked": _rows(issues, blocked),
        "allowed_issue_keys": [i["issue_key"] for i in issues],
        "allowed_statuses": sorted({i["status"] for i in issues if i.get("status")}),
    }
