from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class TranscriptEntryResponse(BaseModel):
    id: str
    interview_id: str
    question_id: str | None = None
    submission_id: str | None = None
    execution_result_id: str | None = None
    event_id: str | None = None
    sequence: int
    speaker: str
    probe_intent: str | None = None
    content: str
    content_hash: str
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class QuestionTranscriptGroup(BaseModel):
    question_id: str | None
    entries: list[TranscriptEntryResponse]


class TranscriptIntegrityResponse(BaseModel):
    interview_id: str
    valid: bool
    entry_count: int
    reason: str | None = None
