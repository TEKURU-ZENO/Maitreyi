from sqlalchemy import ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database.base import Base, TimestampMixin, new_uuid_str


class CandidateProfile(Base, TimestampMixin):
    __tablename__ = "candidate_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    target_role: Mapped[str] = mapped_column(String(64), default="SDE", nullable=False)
    experience_level: Mapped[str] = mapped_column(String(32), default="Fresher", nullable=False)
    primary_language: Mapped[str] = mapped_column(String(32), default="python", nullable=False)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)

    user = relationship("User", back_populates="profile")


class CandidateSkill(Base, TimestampMixin):
    __tablename__ = "candidate_skills"
    __table_args__ = (UniqueConstraint("user_id", "skill", name="uq_candidate_skills_user_skill"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    skill: Mapped[str] = mapped_column(String(80), nullable=False)
    proficiency: Mapped[int] = mapped_column(Integer, default=3, nullable=False)

    user = relationship("User", back_populates="skills")


class CandidatePreference(Base, TimestampMixin):
    __tablename__ = "candidate_preferences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    preferred_difficulty: Mapped[str] = mapped_column(String(24), default="Medium", nullable=False)
    preferred_duration_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    preferred_languages: Mapped[list[str]] = mapped_column(
        JSON,
        default=lambda: ["python"],
        nullable=False,
    )

    user = relationship("User", back_populates="preferences")
