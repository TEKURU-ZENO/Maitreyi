from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.execution.schemas import ExecutionResultResponse


class WorkspaceDraftUpsertRequest(BaseModel):
    question_id: str
    interview_id: str | None = None
    language: Literal["python", "javascript", "java", "cpp"]
    source_code: str = Field(..., max_length=100_000)


class WorkspaceDraftResponse(BaseModel):
    question_id: str
    interview_id: str | None = None
    language: str
    source_code: str
    updated_at: datetime


class SubmissionCreateRequest(BaseModel):
    question_id: str
    interview_id: str | None = None
    language: Literal["python", "javascript", "java", "cpp"] = "python"
    mode: Literal["run", "submit"] = "submit"
    source_code: str = Field(..., min_length=1, max_length=100_000)


class SubmissionResponse(BaseModel):
    id: str
    user_id: str
    interview_id: str | None = None
    question_id: str
    question_version_id: str
    version_number: int
    mode: str
    language: str
    source_code: str
    code_sha256: str
    status: str
    created_at: datetime
    execution_result: ExecutionResultResponse | None = None
