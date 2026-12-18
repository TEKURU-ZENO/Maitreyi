from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class InterviewConfigurationRequest(BaseModel):
    job_role: Literal["SDE", "Frontend", "Backend", "AI/ML"] = "SDE"
    experience_level: Literal["Fresher", "Junior", "Intermediate"] = "Fresher"
    interview_type: Literal["DSA", "Technical", "Mixed"] = "DSA"
    difficulty: Literal["Easy", "Medium", "Hard"] = "Easy"
    programming_language: Literal["python", "javascript", "java", "cpp"] = "python"
    duration_minutes: Literal[15, 30, 45] = 30
    question_slug: str | None = Field(
        default=None,
        description="Optional explicit verified question slug for targeted practice.",
    )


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


class InterviewResponse(BaseModel):
    id: str
    user_id: str
    status: str
    config_snapshot: dict
    duration_minutes: int
    active_question_index: int
    started_at: datetime | None = None
    expires_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    questions: list[InterviewQuestionItem]
