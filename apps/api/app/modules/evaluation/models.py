from sqlalchemy import Boolean, Float, ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database.base import Base, TimestampMixin, new_uuid_str


class Evaluation(Base, TimestampMixin):
    __tablename__ = "evaluations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    interview_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("interviews.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    rubric_version: Mapped[str] = mapped_column(String(24), default="1.0", nullable=False)
    evaluator_version: Mapped[str] = mapped_column(String(32), default="2.0", nullable=False)
    overall_score: Mapped[float] = mapped_column(Float, nullable=False)
    deterministic_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    reasoning_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    communication_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    assisted_ratio: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    dimension_scores: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    intelligence_dimensions: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    intelligence_evidence: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    deterministic_metrics: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    model_judgments: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    ai_attribution: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    candidate_archetype: Mapped[str] = mapped_column(String(64), default="UNCLASSIFIED", nullable=False)
    missing_evidence: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    contradictory_evidence: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    strengths: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    weaknesses: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    recommendations: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    is_overridden: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    original_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    override_reviewer_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    override_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    evidence_items: Mapped[list["EvaluationEvidence"]] = relationship(
        "EvaluationEvidence",
        back_populates="evaluation",
        cascade="all, delete-orphan",
    )


class EvaluationEvidence(Base, TimestampMixin):
    __tablename__ = "evaluation_evidence"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    evaluation_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("evaluations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    dimension: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(32), nullable=False)
    evidence_ref_id: Mapped[str] = mapped_column(String(36), nullable=False)
    quote: Mapped[str | None] = mapped_column(Text, nullable=True)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)

    evaluation: Mapped["Evaluation"] = relationship("Evaluation", back_populates="evidence_items")
