from sqlalchemy import ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database.base import Base, TimestampMixin, new_uuid_str


class JobDescriptionPlan(Base, TimestampMixin):
    """Stores parsed Job Description competency graphs, editable interview sections, and synthesized rubrics (Phase B)."""

    __tablename__ = "jd_interview_plans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    organization_id: Mapped[str | None] = mapped_column(String(36), index=True, nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    raw_jd_text: Mapped[str] = mapped_column(Text, nullable=False)
    detected_role: Mapped[str] = mapped_column(String(64), default="AI/ML", nullable=False)
    interview_type: Mapped[str] = mapped_column(String(64), default="AI/ML", nullable=False)
    seniority_level: Mapped[str] = mapped_column(String(32), default="Intermediate", nullable=False)
    recommended_difficulty: Mapped[str] = mapped_column(String(24), default="Medium", nullable=False)
    recommended_duration_minutes: Mapped[int] = mapped_column(Integer, default=45, nullable=False)
    mandatory_skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    optional_skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    interview_sections: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    selected_question_slugs: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    rubric_weights: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    intelligence_focus: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    competency_evidence: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    competency_coverage: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    responsibilities: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    approved_by_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    ai_attribution: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="DRAFT", nullable=False)
    published_assessment_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
