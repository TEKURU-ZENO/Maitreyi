from datetime import datetime
from typing import Any

from pydantic import BaseModel


class TestCaseExecutionDetail(BaseModel):
    ordinal: int
    visibility: str  # public | hidden
    passed: bool
    runtime_ms: float
    input_data: dict[str, Any] | None = None
    expected_output: Any = None
    actual_output: Any = None
    error: str | None = None
    redacted: bool = False


class ExecutionResultResponse(BaseModel):
    id: str
    submission_id: str
    provider: str
    verdict: str
    passed_count: int
    total_count: int
    public_passed_count: int
    public_total_count: int
    hidden_passed_count: int
    hidden_total_count: int
    runtime_ms: float
    memory_kb: int | None = None
    stdout: str | None = None
    stderr: str | None = None
    compile_output: str | None = None
    test_case_results: list[TestCaseExecutionDetail]
    created_at: datetime


class ExecutionHealthResponse(BaseModel):
    configured_mode: str
    active_provider: str
    judge0_reachable: bool
    supported_languages: list[str]
