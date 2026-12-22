"""Project-scoped API for editing, reviewing and simulating a send."""
import logging
from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query

from app import reports
from app.report_auth import ReportActor, require_report_actor
from app.schemas import ReportAction, ReportActionResult, ReportEdit, ReportEvent, ReportHistory, ReportListItem, ReportResponse

router = APIRouter(prefix="/reports", tags=["Reports"])
logger = logging.getLogger(__name__)
Actor = Annotated[ReportActor, Depends(require_report_actor)]


def require_report_scope(actor: ReportActor, project_id: str, action: str):
    if actor.project_id != project_id:
        logger.info("actor=%s requested_project=%s action=%s outcome=forbidden_project",
                    actor.actor_id, project_id, action)
        raise HTTPException(status_code=403, detail="forbidden_project")


def _storage_call(operation, *args, audit=None):
    try:
        result = operation(*args)
    except reports.ReportNotFound as exc:
        if audit:
            logger.info("%s outcome=report_not_found", audit)
        raise HTTPException(status_code=404, detail="report_not_found") from exc
    except reports.ReportConflict as exc:
        if audit:
            logger.info("%s outcome=%s", audit, exc)
        headers = {}
        if isinstance(exc, reports.RevisionConflict):
            headers["X-Report-Revision-Reason"] = exc.reason
            if exc.line is not None:
                headers["X-Report-Revision-Line"] = str(exc.line)
        raise HTTPException(status_code=409, detail=str(exc), headers=headers) from exc
    except (psycopg.Error, KeyError) as exc:
        logger.error("report review storage error: %s", type(exc).__name__)
        raise HTTPException(status_code=503, detail="report_storage_unavailable") from exc
    if audit:
        logger.info("%s outcome=ok", audit)
    return result


@router.get("", response_model=list[ReportListItem])
def list_project_reports(actor: Actor):
    return _storage_call(reports.list_reports, actor.project_id)


@router.get("/{report_id}/history", response_model=ReportHistory)
def read_report_history(report_id: UUID, actor: Actor):
    return _storage_call(reports.report_history, report_id, actor.project_id,
                         audit=f"report_id={report_id} actor={actor.actor_id} action=history")


@router.patch("/{report_id}", response_model=ReportResponse)
def revise_report(report_id: UUID, edit: ReportEdit, actor: Actor):
    return _storage_call(
        reports.edit_report, report_id, actor.project_id, actor.actor_id, edit,
        audit=f"report_id={report_id} actor={actor.actor_id} version={edit.version} action=edit",
    )


@router.delete("/{report_id}", response_model=ReportEvent)
def delete_report(report_id: UUID, version: Annotated[int, Query(ge=1)], actor: Actor):
    audit = f"report_id={report_id} actor={actor.actor_id} version={version} action=delete"
    if actor.role != "pm":
        logger.info("%s outcome=report_pm_required", audit)
        raise HTTPException(status_code=403, detail="report_pm_required")
    return _storage_call(reports.delete_report, report_id, actor.project_id, actor.actor_id, version, audit=audit)


@router.post("/{report_id}/actions", response_model=ReportActionResult)
def review_report(report_id: UUID, action: ReportAction, actor: Actor):
    audit = f"report_id={report_id} actor={actor.actor_id} version={action.version} action={action.action}"
    if action.action in ("approve", "reject") and actor.role != "pm":
        logger.info("%s outcome=report_pm_required", audit)
        raise HTTPException(status_code=403, detail="report_pm_required")
    return _storage_call(reports.apply_report_action, report_id, actor.project_id, actor.actor_id, action,
                         audit=audit)
