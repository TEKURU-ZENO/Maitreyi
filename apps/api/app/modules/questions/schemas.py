from typing import Any

from pydantic import BaseModel, Field


class PublicTestCaseResponse(BaseModel):
    id: str
    ordinal: int
    input_data: dict[str, Any]
    expected_output: Any
    explanation: str | None = None


class QuestionSummaryResponse(BaseModel):
    id: str
    code: str
    slug: str
    title: str
    topic: str
    difficulty: str
    interview_types: list[str] = Field(default_factory=lambda: ["DSA"])
    skills: list[str]
    supported_languages: list[str]
    expected_complexity: dict[str, str]
    quality_score: float = 95.0


class QuestionDetailResponse(QuestionSummaryResponse):
    version: str
    description_markdown: str
    constraints: list[str]
    starter_code: dict[str, str]
    entry_function: str
    parameter_order: list[str]
    source_attribution: str = "MAITREYI Verified Problem Bank"
    license_spdx: str = "CC-BY-4.0"
    public_test_cases: list[PublicTestCaseResponse]
