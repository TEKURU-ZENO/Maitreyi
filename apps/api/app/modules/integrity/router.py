from typing import Any

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.infrastructure.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.integrity.service import (
    IntegritySignalInput,
    record_integrity_signal,
    summarize_interview_integrity,
)
from app.modules.interviews.service import get_owned_interview

router = APIRouter(prefix="/integrity", tags=["integrity"])


@router.post("/{interview_id}/events", status_code=status.HTTP_201_CREATED)
def post_integrity_signal(
    interview_id: str,
    payload: IntegritySignalInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return record_integrity_signal(db, current_user, interview_id, payload)


@router.get("/{interview_id}/summary")
def get_integrity_summary(
    interview_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    iv = get_owned_interview(db, current_user, interview_id, allow_recruiter=True)
    return summarize_interview_integrity(db, iv.id)
