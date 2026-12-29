"""Persistence for weekly report drafts."""
import os
import re
from typing import Literal
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from app.report_evidence import revision_error

from app.schemas import (
    ReportAction, ReportActionResult, ReportCreate, ReportEdit, ReportEvent,
    ReportHistory, ReportListItem, ReportResponse,
)


class ReportNotFound(Exception):
    pass


class ReportLookupAmbiguous(Exception):
    def __init__(self, candidates: list[UUID]):
        self.candidates = candidates
        super().__init__("report_lookup_ambiguous")


class ReportConflict(Exception):
    pass


class RevisionConflict(ReportConflict):
    def __init__(self, reason: str, line: int | None):
        super().__init__("report_revision_evidence_mismatch")
        self.reason = reason
        self.line = line


def _connect():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row, connect_timeout=5)


def _snapshot(conn, report_id):
    conn.execute(
        """
        INSERT INTO report_versions (report_id, version, content, sources, evidence, missing_sources, status)
        SELECT report_id, version, content, sources, evidence, missing_sources, status
        FROM reports WHERE report_id = %s
        """,
        (report_id,),
    )


def save_draft(
    report: ReportCreate, *, actor_id: str, run_id: UUID | None = None,
    missing_sources: tuple[Literal["rag", "jira"], ...] = (),
) -> ReportResponse:
    evidence = [item.model_dump(mode="json") for item in report.evidence]
    with _connect() as conn:
        row = conn.execute(
            """
            INSERT INTO reports (
                project_id, sprint_id, period_start, period_end, content, sources, evidence,
                generation_run_id, missing_sources
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING *
            """,
            (report.project_id, report.sprint_id, report.period_start,
             report.period_end, report.content, Jsonb(report.sources), Jsonb(evidence),
             run_id, Jsonb(list(missing_sources))),
        ).fetchone()
        _snapshot(conn, row["report_id"])
        _event(conn, row["report_id"], row["version"], actor_id, "created")
        return ReportResponse.model_validate(row)


def find_report(report_id: UUID, project_id: str) -> ReportResponse | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM reports WHERE report_id = %s AND project_id = %s AND deleted_at IS NULL",
            (report_id, project_id),
        ).fetchone()
    return ReportResponse.model_validate(row) if row is not None else None



def list_reports(project_id: str) -> list[ReportListItem]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT report_id, project_id, sprint_id, period_start, period_end, status, version, updated_at
            FROM reports WHERE project_id = %s AND deleted_at IS NULL ORDER BY updated_at DESC, report_id
            """,
            (project_id,),
        ).fetchall()
    return [ReportListItem.model_validate(row) for row in rows]


def _scoped_report(conn, report_id, project_id, *, lock=False):
    if lock:
        sql = "SELECT * FROM reports WHERE report_id = %s AND project_id = %s AND deleted_at IS NULL FOR UPDATE"
    else:
        sql = "SELECT * FROM reports WHERE report_id = %s AND project_id = %s AND deleted_at IS NULL"
    row = conn.execute(sql, (report_id, project_id)).fetchone()
    if row is None:
        raise ReportNotFound()
    return row


def _history_rows(conn, report_id: UUID) -> ReportHistory:
    versions = conn.execute(
        "SELECT * FROM report_versions WHERE report_id = %s ORDER BY version DESC", (report_id,),
    ).fetchall()
    events = conn.execute(
        "SELECT * FROM report_events WHERE report_id = %s ORDER BY occurred_at, event_id", (report_id,),
    ).fetchall()
    return versions, events


def report_history(report_id: UUID, project_id: str) -> ReportHistory:
    with _connect() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        row = _scoped_report(conn, report_id, project_id)
        versions, events = _history_rows(conn, report_id)
    return ReportHistory.model_validate({"report": row, "versions": versions, "events": events})


def resolve_report_lookup(query: str, projects: tuple[str, ...]) -> tuple[UUID, Literal["id", "prefix"]]:
    text = query.strip()
    try:
        report_id = UUID(text)
    except ValueError:
        report_id = None
    if report_id is None and not re.fullmatch(r"[0-9a-fA-F-]{4,36}", text):
        raise ReportNotFound()
    project_filter = list(projects)
    with _connect() as conn:
        if report_id is not None:
            row = conn.execute(
                "SELECT report_id FROM reports WHERE report_id = %s AND project_id = ANY(%s) AND deleted_at IS NULL",
                (report_id, project_filter),
            ).fetchone()
            if row is None:
                raise ReportNotFound()
            return report_id, "id"
        pattern = f"{text.lower()}%"
        rows = conn.execute(
            """
            SELECT report_id FROM reports
            WHERE deleted_at IS NULL AND project_id = ANY(%s) AND report_id::text LIKE %s
            ORDER BY updated_at DESC LIMIT 6
            """,
            (project_filter, pattern),
        ).fetchall()
    if not rows:
        raise ReportNotFound()
    if len(rows) > 1:
        raise ReportLookupAmbiguous([row["report_id"] for row in rows])
    return rows[0]["report_id"], "prefix"


def report_history_by_id(report_id: UUID, projects: tuple[str, ...]) -> ReportHistory:
    with _connect() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        row = conn.execute(
            "SELECT * FROM reports WHERE report_id = %s AND project_id = ANY(%s) AND deleted_at IS NULL",
            (report_id, list(projects)),
        ).fetchone()
        if row is None:
            raise ReportNotFound()
        versions, events = _history_rows(conn, report_id)
    return ReportHistory.model_validate({"report": row, "versions": versions, "events": events})


def _event(conn, report_id, version, actor_id, action, reason=None):
    return conn.execute(
        """
        INSERT INTO report_events (report_id, version, actor_id, action, reason)
        VALUES (%s, %s, %s, %s, %s) RETURNING *
        """,
        (report_id, version, actor_id, action, reason),
    ).fetchone()


def _check_version(row, version):
    if row["version"] != version:
        raise ReportConflict("report_version_changed")


def save_regenerated_draft(
    current: ReportResponse, report: ReportCreate, *, actor_id: str, run_id: UUID,
) -> ReportResponse:
    with _connect() as conn:
        row = _scoped_report(conn, current.report_id, current.project_id, lock=True)
        _check_version(row, current.version)
        if row["updated_at"] != current.updated_at:
            raise ReportConflict("report_invalid_transition")
        evidence = [item.model_dump(mode="json") for item in report.evidence]
        new = conn.execute(
            """
            UPDATE reports SET content = %s, sources = %s, evidence = %s, generation_run_id = %s,
                missing_sources = '[]'::jsonb, version = version + 1, status = 'draft',
                updated_at = clock_timestamp()
            WHERE report_id = %s RETURNING *
            """,
            (report.content, Jsonb(report.sources), Jsonb(evidence), run_id, current.report_id),
        ).fetchone()
        _snapshot(conn, current.report_id)
        _event(conn, current.report_id, new["version"], actor_id, "revised", "Regenerated from current evidence")
        return ReportResponse.model_validate(new)


def delete_report(report_id: UUID, project_id: str, actor_id: str, version: int):
    with _connect() as conn:
        row = _scoped_report(conn, report_id, project_id, lock=True)
        _check_version(row, version)
        conn.execute(
            "UPDATE reports SET deleted_at = clock_timestamp() WHERE report_id = %s", (report_id,),
        )
        return _event(conn, report_id, version, actor_id, "deleted")


def edit_report(report_id: UUID, project_id: str, actor_id: str, edit: ReportEdit) -> ReportResponse:
    with _connect() as conn:
        row = _scoped_report(conn, report_id, project_id, lock=True)
        _check_version(row, edit.version)
        if row["status"] == "awaiting_review":
            raise ReportConflict("report_under_review")
        if row["content"] == edit.content:
            return ReportResponse.model_validate(row)
        if error := revision_error(row["content"], edit.content, row["evidence"]):
            raise RevisionConflict(*error)
        new = conn.execute(
            """
            UPDATE reports SET content = %s, version = version + 1, status = 'draft', updated_at = clock_timestamp()
            WHERE report_id = %s RETURNING *
            """,
            (edit.content, report_id),
        ).fetchone()
        _snapshot(conn, report_id)
        _event(conn, report_id, new["version"], actor_id, "revised")
        return ReportResponse.model_validate(new)


_TRANSITIONS = {
    "submit": ("draft", "awaiting_review", "submitted"),
    "approve": ("awaiting_review", "approved", "approved"),
    "reject": ("awaiting_review", "rejected", "rejected"),
}


def _send_report(conn, row, actor_id, reason):
    if row["status"] != "approved":
        raise ReportConflict("report_approval_required")
    if row["generation_run_id"] is None:
        raise ReportConflict("report_sources_unverified")
    if row["missing_sources"] or not row["evidence"]:
        raise ReportConflict("report_evidence_incomplete")
    report_id, version = row["report_id"], row["version"]
    previous = conn.execute(
        "SELECT * FROM report_events WHERE report_id = %s AND version = %s AND action = 'sent'",
        (report_id, version),
    ).fetchone()
    if previous is not None:
        return row, previous
    event = _event(conn, report_id, version, actor_id, "sent", reason)
    updated = conn.execute(
        "UPDATE reports SET updated_at = clock_timestamp() WHERE report_id = %s RETURNING *", (report_id,),
    ).fetchone()
    return updated, event


def apply_report_action(report_id: UUID, project_id: str, actor_id: str, action: ReportAction) -> ReportActionResult:
    with _connect() as conn:
        row = _scoped_report(conn, report_id, project_id, lock=True)
        _check_version(row, action.version)
        if action.action == "send":
            row, event = _send_report(conn, row, actor_id, action.reason)
        else:
            previous, status, event_type = _TRANSITIONS[action.action]
            if row["status"] != previous:
                raise ReportConflict("report_invalid_transition")
            row = conn.execute(
                "UPDATE reports SET status = %s, updated_at = clock_timestamp() WHERE report_id = %s RETURNING *",
                (status, report_id),
            ).fetchone()
            conn.execute(
                "UPDATE report_versions SET status = %s WHERE report_id = %s AND version = %s",
                (status, report_id, action.version),
            )
            event = _event(conn, report_id, action.version, actor_id, event_type, action.reason)
        return ReportActionResult(report=ReportResponse.model_validate(row), event=ReportEvent.model_validate(event))
