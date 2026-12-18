from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

InterviewTypeLiteral = Literal[
    "DSA",
    "Technical",
    "Mixed",
    "Backend",
    "Frontend",
    "Full-Stack",
    "AI/ML",
    "Data Engineering",
    "Database",
    "System Design",
    "Cloud & DevOps",
    "Cybersecurity",
    "Behavioral",
]

JobRoleLiteral = Literal[
    "SDE",
    "Frontend",
    "Backend",
    "Full-Stack",
    "AI/ML",
    "Data Engineering",
    "DevOps",
    "Cybersecurity",
]


class InterviewConfigurationRequest(BaseModel):
    job_role: JobRoleLiteral = "SDE"
    experience_level: Literal["Fresher", "Junior", "Intermediate", "Senior"] = "Fresher"
    interview_type: InterviewTypeLiteral = "DSA"
    difficulty: Literal["Easy", "Medium", "Hard"] = "Easy"
    programming_language: Literal["python", "javascript", "java", "cpp"] = "python"
    duration_minutes: Literal[15, 30, 45, 60] = 30
    allow_ai_assistant: bool = False
    enable_voice_mode: bool = False
    question_slug: str | None = Field(
        default=None,
        description="Optional explicit verified question slug for targeted practice.",
    )


class MediaConsentUpdateRequest(BaseModel):
    voice_enabled: bool = False
    video_enabled: bool = False
    recording_consent: bool = False


class MediaConsentResponse(BaseModel):
    interview_id: str
    voice_enabled: bool
    video_enabled: bool
    recording_consent: bool
    revoked_at: datetime | None = None


class InterviewQuestionItem(BaseModel):
    id: str
    ordinal: int
    question_id: str
    question_code: str
    question_slug: str
    question_title: str
    difficulty: str
    topic: str
    status: str
    allocated_seconds: int = 900
    time_spent_seconds: int = 0
    attempts_count: int = 0
    skipped: bool = False


class InterviewResponse(BaseModel):
    id: str
    user_id: str
    status: str
    config_snapshot: dict[str, Any]
    duration_minutes: int
    active_question_index: int
    remaining_seconds: int | None = None
    started_at: datetime | None = None
    expires_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    questions: list[InterviewQuestionItem]


class InterviewEventResponse(BaseModel):
    id: str
    sequence: int
    event_type: str
    actor: str
    schema_version: str
    idempotency_key: str | None = None
    prev_hash: str | None = None
    event_hash: str
    payload: dict[str, Any]
    created_at: datetime


class SessionRecoveryResponse(BaseModel):
    interview: InterviewResponse
    server_time: datetime
    remaining_seconds: int | None
    active_question_slug: str | None
    restored_draft_code: str | None
    restored_language: str
    last_event_sequence: int
    transcript_count: int
    event_integrity_valid: bool
