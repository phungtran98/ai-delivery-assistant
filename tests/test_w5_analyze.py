"""W5: overdue/blocked + summary guards (static; không gọi LLM)."""
import json
from datetime import date
from pathlib import Path

import pytest

from app.agent.analyze import (
    blocked_issue_keys,
    overdue_issue_keys,
    sprint_health_evidence,
    summarize_sprint_health,
    validate_summary_against_evidence,
)

ISSUES = json.loads((Path(__file__).resolve().parents[1] / "data/jira/issues.json").read_text())
AS_OF = date(2026, 11, 18)


def _alpha_sprint_12():
    return [i for i in ISSUES if i["project_id"] == "ALPHA" and i["sprint_id"] == 12]


def test_overdue_alpha_sprint_12():
    keys = overdue_issue_keys(_alpha_sprint_12(), AS_OF)
    assert keys == ["ALPHA-102", "ALPHA-103", "ALPHA-105", "ALPHA-107"]


def test_blocked_alpha_sprint_12():
    keys = blocked_issue_keys(_alpha_sprint_12())
    assert keys == ["ALPHA-103", "ALPHA-107"]


def test_sprint_health_evidence_closed_set():
    ev = sprint_health_evidence(_alpha_sprint_12(), AS_OF)
    assert ev["as_of"] == "2026-11-18"
    assert [r["issue_key"] for r in ev["overdue"]] == [
        "ALPHA-102", "ALPHA-103", "ALPHA-105", "ALPHA-107",
    ]
    assert [r["issue_key"] for r in ev["blocked"]] == ["ALPHA-103", "ALPHA-107"]
    assert "Blocked" in ev["allowed_statuses"]
    for row in ev["overdue"] + ev["blocked"]:
        assert set(row) == {"issue_key", "status", "due_date", "blocker"}
        assert row["issue_key"] in ev["allowed_issue_keys"]


def test_validate_inputs_reject_bad_as_of_and_issues():
    with pytest.raises(TypeError, match="as_of"):
        sprint_health_evidence(_alpha_sprint_12(), "2026-11-18")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="list"):
        sprint_health_evidence("x", AS_OF)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="issue_key"):
        sprint_health_evidence([{"status": "Done"}], AS_OF)


def test_validate_summary_rejects_foreign_key_and_status():
    ev = sprint_health_evidence(_alpha_sprint_12(), AS_OF)
    validate_summary_against_evidence("ALPHA-103 is Blocked.", ev)
    with pytest.raises(ValueError, match="issue_key outside evidence"):
        validate_summary_against_evidence("See BETA-999 and ALPHA-103.", ev)
    # ALPHA sprint có đủ status thường gặp; dùng evidence thu hẹp để test status
    narrow = {
        "allowed_issue_keys": ["ALPHA-101"],
        "allowed_statuses": ["Done"],
    }
    with pytest.raises(ValueError, match="status outside evidence"):
        validate_summary_against_evidence("ALPHA-101 is Blocked.", narrow)


def test_summarize_validates_before_api_call(monkeypatch):
    """Static: lỗi input xảy ra trước khi tạo/ gọi OpenAI client."""
    called = {"client": False}

    class _Boom:
        def __init__(self, *a, **k):
            called["client"] = True

    monkeypatch.setattr("app.agent.analyze.OpenAI", _Boom)
    with pytest.raises(TypeError, match="as_of"):
        summarize_sprint_health(_alpha_sprint_12(), "2026-11-18")  # type: ignore[arg-type]
    assert called["client"] is False
