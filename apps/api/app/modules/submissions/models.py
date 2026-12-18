from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database.base import Base, TimestampMixin, new_uuid_str


class WorkspaceDraft(Base, TimestampMixin):
    """Auto-saved working code buffer so candidates survive refreshes and reconnects."""

    __tablename__ = "workspace_drafts"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "question_id",
            "language",
            "interview_scope",
            name="uq_workspace_draft_scope",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    question_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("questions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    interview_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("interviews.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    interview_scope: Mapped[str] = mapped_column(String(40), default="practice", nullable=False)
    language: Mapped[str] = mapped_column(String(32), nullable=False)
    source_code: Mapped[str] = mapped_column(Text, nullable=False)


class Submission(Base, TimestampMixin):
    """Immutable versioned code submission."""

    __tablename__ = "submissions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    interview_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("interviews.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    question_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("questions.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    question_version_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("question_versions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    mode: Mapped[str] = mapped_column(String(16), default="submit", nullable=False)  # run | submit
    language: Mapped[str] = mapped_column(String(32), nullable=False)
    source_code: Mapped[str] = mapped_column(Text, nullable=False)
    code_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="QUEUED", index=True, nullable=False)

    execution_result: Mapped["ExecutionResult | None"] = relationship(
        "ExecutionResult",
        back_populates="submission",
        uselist=False,
        cascade="all, delete-orphan",
    )
