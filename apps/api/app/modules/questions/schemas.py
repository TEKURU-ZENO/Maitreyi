from typing import Any

from pydantic import BaseModel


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
    skills: list[str]
    supported_languages: list[str]
    expected_complexity: dict[str, str]


class QuestionDetailResponse(QuestionSummaryResponse):
    version: str
    description_markdown: str
    constraints: list[str]
    starter_code: dict[str, str]
    entry_function: str
    parameter_order: list[str]
    public_test_cases: list[PublicTestCaseResponse]
