from sqlalchemy import Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database.base import Base, TimestampMixin, new_uuid_str


class AssistantInteraction(Base, TimestampMixin):
    """Controlled ASK / PLAN / AGENT interaction audit trail with explicit candidate approval & rollback (Phase 09)."""

    __tablename__ = "assistant_interactions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    interview_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("interviews.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    question_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("questions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    language: Mapped[str] = mapped_column(String(32), default="python", nullable=False)
    mode: Mapped[str] = mapped_column(String(16), index=True, nullable=False)  # ASK | PLAN | AGENT
    user_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    editor_context: Mapped[str] = mapped_column(Text, default="", nullable=False)
    assistant_response: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    diff_unified: Mapped[str | None] = mapped_column(Text, nullable=True)
    previous_code_snapshot: Mapped[str | None] = mapped_column(Text, nullable=True)
    decision: Mapped[str] = mapped_column(String(24), default="INFO_ONLY", nullable=False)


class CodeProvenanceRecord(Base, TimestampMixin):
    """Separates independent vs AI-assisted code contributions per submission (Phase 9.4)."""

    __tablename__ = "code_provenance_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    interview_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("interviews.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    question_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("questions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    submission_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("submissions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    interaction_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("assistant_interactions.id", ondelete="SET NULL"),
        nullable=True,
    )
    source_type: Mapped[str] = mapped_column(String(32), default="INDEPENDENT", nullable=False)
    code_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    assisted_char_ratio: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
