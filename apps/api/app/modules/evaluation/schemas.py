from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class EvaluationEvidenceItemResponse(BaseModel):
    id: str
    dimension: str
    evidence_type: str
    evidence_ref_id: str
    quote: str | None = None
    rationale: str


class EvaluationOverrideRequest(BaseModel):
    dimension_scores: dict[str, float]
    notes: str = Field(..., min_length=5, max_length=2000)


class EvaluationResponse(BaseModel):
    id: str
    interview_id: str
    rubric_version: str
    evaluator_version: str
    overall_score: float
    deterministic_score: float
    reasoning_score: float
    communication_score: float
    confidence: float
    assisted_ratio: float
    dimension_scores: dict[str, float]
    intelligence_dimensions: dict[str, float | None] = Field(default_factory=dict)
    intelligence_evidence: dict[str, dict[str, Any]] = Field(default_factory=dict)
    deterministic_metrics: dict[str, Any] = Field(default_factory=dict)
    model_judgments: dict[str, Any] = Field(default_factory=dict)
    ai_attribution: dict[str, Any] = Field(default_factory=dict)
    candidate_archetype: str = "UNCLASSIFIED"
    rubric_weights: dict[str, float] = Field(default_factory=dict)
    missing_evidence: list[str]
    contradictory_evidence: list[str]
    strengths: list[str]
    weaknesses: list[str]
    recommendations: list[str]
    is_overridden: bool = False
    original_snapshot: dict[str, Any] | None = None
    override_reviewer_id: str | None = None
    override_notes: str | None = None
    evidence_items: list[EvaluationEvidenceItemResponse]
    created_at: datetime
