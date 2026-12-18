from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.infrastructure.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.transcripts.schemas import (
    QuestionTranscriptGroup,
    TranscriptEntryResponse,
    TranscriptIntegrityResponse,
)
from app.modules.transcripts.service import (
    export_transcript_markdown,
    group_transcript_by_question,
    list_transcript,
    verify_transcript_integrity,
)

router = APIRouter(prefix="/transcripts", tags=["transcripts"])


@router.get("/{interview_id}", response_model=list[TranscriptEntryResponse])
def read_transcript(
    interview_id: str,
    question_id: str | None = Query(default=None),
    speaker: str | None = Query(default=None),
    q: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TranscriptEntryResponse]:
    return list_transcript(
        db,
        current_user,
        interview_id=interview_id,
        question_id=question_id,
        speaker=speaker,
        search_query=q,
    )


@router.get("/{interview_id}/grouped", response_model=list[QuestionTranscriptGroup])
def read_grouped_transcript(
    interview_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[QuestionTranscriptGroup]:
    return group_transcript_by_question(db, current_user, interview_id)


@router.get("/{interview_id}/integrity", response_model=TranscriptIntegrityResponse)
def check_transcript_integrity(
    interview_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TranscriptIntegrityResponse:
    return verify_transcript_integrity(db, current_user, interview_id)


@router.get("/{interview_id}/export")
def export_transcript(
    interview_id: str,
    format: Literal["json", "markdown"] = Query(default="markdown"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if format == "json":
        return list_transcript(db, current_user, interview_id)
    md = export_transcript_markdown(db, current_user, interview_id)
    return PlainTextResponse(content=md, media_type="text/markdown; charset=utf-8")


@router.patch("/{interview_id}/{entry_id}")
@router.delete("/{interview_id}/{entry_id}")
def block_transcript_tampering(interview_id: str, entry_id: str) -> None:
    _ = (interview_id, entry_id)
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Transcript entries are immutable historical evidence and cannot be modified or deleted.",
    )
