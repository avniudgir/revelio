from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Confession, ModerationStatus, Report
from backend.schemas import AdminReport, ConfessionPending, ModerationConfirmation, ReportResolution
from backend.security import rate_limit, require_admin

router = APIRouter(
    prefix="/admin",
    tags=["moderation"],
    dependencies=[
        Depends(rate_limit("admin", limit=20)),
        Depends(require_admin),
    ],
)
DatabaseSession = Annotated[Session, Depends(get_db)]


@router.get("/confessions", response_model=list[ConfessionPending])
def list_pending_confessions(db: DatabaseSession) -> list[Confession]:
    statement = (
        select(Confession)
        .where(Confession.status == ModerationStatus.PENDING)
        .order_by(Confession.created_at.asc())
    )
    return list(db.scalars(statement).all())


def get_pending_confession(confession_id: UUID, db: Session) -> Confession:
    confession = db.get(Confession, confession_id)
    if confession is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Confession not found.")
    if confession.status != ModerationStatus.PENDING:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This confession has already been moderated.")
    return confession


@router.get("/reports", response_model=list[AdminReport])
def list_unreviewed_reports(db: DatabaseSession) -> list[AdminReport]:
    statement = (
        select(Report, Confession)
        .join(Confession, Report.confession_id == Confession.id)
        .where(Report.reviewed_at.is_(None))
        .order_by(Report.created_at.asc())
    )
    return [
        AdminReport(
            id=report.id,
            confession_id=confession.id,
            confession_text=confession.text,
            category=confession.category,
            reason=report.reason,
            created_at=report.created_at,
        )
        for report, confession in db.execute(statement).all()
    ]


@router.post("/reports/{report_id}/resolve", status_code=status.HTTP_204_NO_CONTENT)
def resolve_report(
    report_id: UUID,
    resolution: ReportResolution,
    db: DatabaseSession,
) -> None:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    if report.reviewed_at is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This report has already been reviewed.")

    if resolution.remove_confession:
        confession = db.get(Confession, report.confession_id)
        if confession is not None and confession.status == ModerationStatus.APPROVED:
            confession.status = ModerationStatus.REJECTED
    report.reviewed_at = datetime.now(timezone.utc)
    db.commit()


@router.post(
    "/confessions/{confession_id}/approve",
    response_model=ConfessionPending,
)
def approve_confession(
    confession_id: UUID,
    confirmation: ModerationConfirmation,
    db: DatabaseSession,
) -> Confession:
    confession = get_pending_confession(confession_id, db)
    confession.status = ModerationStatus.APPROVED
    db.commit()
    db.refresh(confession)
    return confession


@router.post("/confessions/{confession_id}/reject", status_code=status.HTTP_204_NO_CONTENT)
def reject_confession(confession_id: UUID, db: DatabaseSession) -> None:
    confession = get_pending_confession(confession_id, db)
    confession.status = ModerationStatus.REJECTED
    db.commit()
