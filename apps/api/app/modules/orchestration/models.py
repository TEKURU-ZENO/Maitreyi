from sqlalchemy import ForeignKey, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database.base import Base, TimestampMixin, new_uuid_str


class InterviewEvent(Base, TimestampMixin):
    """Append-only server-authoritative timeline of interview state transitions and actions."""

    __tablename__ = "interview_events"
    __table_args__ = (
        UniqueConstraint("interview_id", "sequence", name="uq_interview_events_seq"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    interview_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("interviews.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    actor: Mapped[str] = mapped_column(String(32), default="system", nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    interview = relationship("Interview", back_populates="events")
