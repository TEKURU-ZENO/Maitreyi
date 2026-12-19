from sqlalchemy import ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database.base import Base, TimestampMixin, new_uuid_str


class IntegritySignalEvent(Base, TimestampMixin):
    """Privacy-conscious session work-pattern and focus telemetry attached as reviewer context (Phase D)."""

    __tablename__ = "integrity_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    interview_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("interviews.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    question_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    signal_type: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    severity: Mapped[str] = mapped_column(String(24), default="info", nullable=False)
    origin: Mapped[str] = mapped_column(String(32), default="client_browser_untrusted", nullable=False)
    trust_level: Mapped[str] = mapped_column(String(36), default="UNVERIFIED_CLIENT_TELEMETRY", nullable=False)
    client_sequence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    anomaly_flag: Mapped[str | None] = mapped_column(String(64), nullable=True)
    details_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
