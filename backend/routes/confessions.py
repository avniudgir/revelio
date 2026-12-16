from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Confession, ConfessionCategory, ModerationStatus, Report
from backend.schemas import ConfessionCreate, ConfessionPublic, ReportCreate, ReportReceipt, SubmissionReceipt
from backend.security import rate_limit

router = APIRouter(tags=["confessions"])
DatabaseSession = Annotated[Session, Depends(get_db)]


@router.get("/confessions", response_model=list[ConfessionPublic])
def list_confessions(
    db: DatabaseSession,
    category: ConfessionCategory | None = None,
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=50, ge=1, le=100),
) -> list[Confession]:
    statement = select(Confession).where(Confession.status == ModerationStatus.APPROVED)
    if category is not None:
        statement = statement.where(Confession.category == category)
    if search:
        statement = statement.where(Confession.text.ilike(f"%{search.strip()}%"))
    statement = statement.order_by(Confession.created_at.desc()).limit(limit)
    return list(db.scalars(statement).all())


@router.post(
    "/confessions",
    response_model=SubmissionReceipt,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("submit", limit=5))],
)
def submit_confession(payload: ConfessionCreate, db: DatabaseSession) -> SubmissionReceipt:
    confession = Confession(
        text=payload.text,
        category=payload.category,
        status=ModerationStatus.PENDING,
    )
    db.add(confession)
    db.add(confession)
    db.commit()
    db.refresh(confession)
    return SubmissionReceipt(
        id=confession.id,
        status=ModerationStatus.PENDING,
        message="Your confession was received and is waiting for moderator review.",
    )


@router.post(
    "/confessions/{confession_id}/report",
    response_model=ReportReceipt,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("report", limit=10))],
)
def report_confession(
    confession_id: UUID,
    payload: ReportCreate,
    db: DatabaseSession,
) -> ReportReceipt:
    confession = db.get(Confession, confession_id)
    if confession is None or confession.status != ModerationStatus.APPROVED:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Confession not found.")
    db.add(Report(confession_id=confession.id, reason=payload.reason))
    db.commit()
    return ReportReceipt(message="Thank you. A moderator will review this report.")
