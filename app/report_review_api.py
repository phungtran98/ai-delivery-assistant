"""Project-scoped API for editing, reviewing and simulating a send."""
import logging
from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException

from app import reports
from app.report_auth import ReportActor, require_report_actor
from app.schemas import ReportAction, ReportActionResult, ReportEdit, ReportHistory, ReportListItem, ReportResponse

router = APIRouter(prefix="/reports", tags=["Reports"])
logger = logging.getLogger(__name__)
Actor = Annotated[ReportActor, Depends(require_report_actor)]


def _storage_call(operation, *args):
    try:
        return operation(*args)
    except reports.ReportNotFound as exc:
        raise HTTPException(status_code=404, detail="report_not_found") from exc
    except reports.ReportConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except (psycopg.Error, KeyError) as exc:
        logger.error("report review storage error: %s", type(exc).__name__)
        raise HTTPException(status_code=503, detail="report_storage_unavailable") from exc


@router.get("", response_model=list[ReportListItem])
def list_project_reports(actor: Actor):
    return _storage_call(reports.list_reports, actor.project_id)


@router.get("/{report_id}/history", response_model=ReportHistory)
def read_report_history(report_id: UUID, actor: Actor):
    return _storage_call(reports.report_history, report_id, actor.project_id)


@router.patch("/{report_id}", response_model=ReportResponse)
def revise_report(report_id: UUID, edit: ReportEdit, actor: Actor):
    return _storage_call(reports.edit_report, report_id, actor.project_id, actor.actor_id, edit)


@router.post("/{report_id}/actions", response_model=ReportActionResult)
def review_report(report_id: UUID, action: ReportAction, actor: Actor):
    if action.action in ("approve", "reject") and actor.role != "pm":
        raise HTTPException(status_code=403, detail="report_pm_required")
    return _storage_call(reports.apply_report_action, report_id, actor.project_id, actor.actor_id, action)
