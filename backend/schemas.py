from __future__ import annotations

import re
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from backend.models import ConfessionCategory, ModerationStatus, ReportReason

_EMAIL_OR_LINK = re.compile(r"(?i)(?:\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b|(?:https?://|www\.)\S+)")
_PHONE_NUMBER = re.compile(r"(?<!\w)\+?\d[\d\s().-]{7,}\d(?!\w)")


class ConfessionCreate(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=500)]
    category: ConfessionCategory

    @field_validator("text")
    @classmethod
    def avoid_contact_details(cls, value: str) -> str:
        if _EMAIL_OR_LINK.search(value) or _PHONE_NUMBER.search(value):
            raise ValueError("Remove email addresses, phone numbers, and links before submitting.")
        return value


class ConfessionPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    text: str
    category: ConfessionCategory
    created_at: datetime


class ConfessionPending(ConfessionPublic):
    status: ModerationStatus


class SubmissionReceipt(BaseModel):
    id: UUID
    status: Literal[ModerationStatus.PENDING]
    message: str


class ReportCreate(BaseModel):
    reason: ReportReason


class ReportReceipt(BaseModel):
    message: str


class AdminReport(BaseModel):
    id: UUID
    confession_id: UUID
    confession_text: str
    category: ConfessionCategory
    reason: ReportReason
    created_at: datetime


class ReportResolution(BaseModel):
    remove_confession: bool


class ModerationConfirmation(BaseModel):
    checklist_confirmed: Literal[True] = Field(
        description="Confirm that you reviewed the confession for personal details, targeting, bullying, threats, and harassment."
    )
