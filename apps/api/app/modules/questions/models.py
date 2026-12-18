from sqlalchemy import Boolean, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database.base import Base, TimestampMixin, new_uuid_str


class Question(Base, TimestampMixin):
    __tablename__ = "questions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    topic: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    difficulty: Mapped[str] = mapped_column(String(24), index=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    active_version: Mapped[str] = mapped_column(String(24), default="1.0", nullable=False)
    review_status: Mapped[str] = mapped_column(String(24), default="APPROVED", nullable=False)

    versions: Mapped[list["QuestionVersion"]] = relationship(
        "QuestionVersion",
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="QuestionVersion.created_at.desc()",
    )


class QuestionVersion(Base, TimestampMixin):
    __tablename__ = "question_versions"
    __table_args__ = (
        UniqueConstraint("question_id", "version", name="uq_question_versions_qid_ver"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    question_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("questions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    version: Mapped[str] = mapped_column(String(24), default="1.0", nullable=False)
    description_markdown: Mapped[str] = mapped_column(Text, nullable=False)
    interview_types: Mapped[list[str]] = mapped_column(JSON, default=lambda: ["DSA"], nullable=False)
    skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    supported_languages: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    constraints: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    expected_complexity: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    starter_code: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    entry_function: Mapped[str] = mapped_column(String(80), nullable=False)
    parameter_order: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    comparison_mode: Mapped[str] = mapped_column(String(32), default="exact", nullable=False)
    followup_probes: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    evaluation_rubric: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    source_attribution: Mapped[str] = mapped_column(
        String(200),
        default="MAITREYI Verified Problem Bank",
        nullable=False,
    )
    license_spdx: Mapped[str] = mapped_column(String(48), default="CC-BY-4.0", nullable=False)
    quality_score: Mapped[float] = mapped_column(Float, default=95.0, nullable=False)

    question: Mapped["Question"] = relationship("Question", back_populates="versions")
    test_cases: Mapped[list["TestCase"]] = relationship(
        "TestCase",
        back_populates="question_version",
        cascade="all, delete-orphan",
        order_by="TestCase.ordinal.asc()",
    )
    reference_solutions: Mapped[list["ReferenceSolution"]] = relationship(
        "ReferenceSolution",
        back_populates="question_version",
        cascade="all, delete-orphan",
    )


class TestCase(Base, TimestampMixin):
    __tablename__ = "test_cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    question_version_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("question_versions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    visibility: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    input_data: Mapped[dict] = mapped_column(JSON, nullable=False)
    expected_output: Mapped[dict | list | int | float | str | bool | None] = mapped_column(
        JSON,
        nullable=True,
    )
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    weight: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    question_version: Mapped["QuestionVersion"] = relationship(
        "QuestionVersion",
        back_populates="test_cases",
    )


class ReferenceSolution(Base, TimestampMixin):
    __tablename__ = "reference_solutions"
    __table_args__ = (
        UniqueConstraint("question_version_id", "language", name="uq_ref_sol_qvid_lang"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    question_version_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("question_versions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    language: Mapped[str] = mapped_column(String(32), nullable=False)
    source_code: Mapped[str] = mapped_column(Text, nullable=False)
    time_complexity: Mapped[str] = mapped_column(String(32), nullable=False)
    space_complexity: Mapped[str] = mapped_column(String(32), nullable=False)

    question_version: Mapped["QuestionVersion"] = relationship(
        "QuestionVersion",
        back_populates="reference_solutions",
    )
