from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database.base import Base, TimestampMixin, new_uuid_str


class Organization(Base, TimestampMixin):
    __tablename__ = "organizations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    owner_user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    plan_tier: Mapped[str] = mapped_column(String(32), default="growth", nullable=False)
    seat_limit: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    monthly_interview_quota: Mapped[int] = mapped_column(Integer, default=500, nullable=False)


class OrganizationMember(Base, TimestampMixin):
    __tablename__ = "organization_members"
    __table_args__ = (UniqueConstraint("organization_id", "user_id", name="uq_org_member"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    organization_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    member_role: Mapped[str] = mapped_column(String(32), default="recruiter", nullable=False)


class RecruiterAssessment(Base, TimestampMixin):
    __tablename__ = "recruiter_assessments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    organization_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    created_by_user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    job_role: Mapped[str] = mapped_column(String(64), default="SDE", nullable=False)
    interview_type: Mapped[str] = mapped_column(String(64), default="DSA", nullable=False)
    difficulty: Mapped[str] = mapped_column(String(24), default="Medium", nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    custom_rubric: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    question_slugs: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)


class CandidateInvitation(Base, TimestampMixin):
    __tablename__ = "candidate_invitations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    assessment_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("recruiter_assessments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    organization_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    candidate_email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    candidate_name: Mapped[str] = mapped_column(String(160), nullable=False)
    invite_token: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="INVITED", nullable=False)
    interview_id: Mapped[str | None] = mapped_column(String(36), index=True, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ReviewerNote(Base, TimestampMixin):
    __tablename__ = "reviewer_notes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    interview_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("interviews.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    reviewer_user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    recommendation: Mapped[str] = mapped_column(String(32), default="HIRE", nullable=False)
    notes: Mapped[str] = mapped_column(Text, nullable=False)


class ReviewerAssignment(Base, TimestampMixin):
    """Independent reviewer assignment with optional AI-score blinding prior to human note submission (Phase 7)."""

    __tablename__ = "reviewer_assignments"
    __table_args__ = (UniqueConstraint("interview_id", "reviewer_user_id", name="uq_interview_reviewer"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    organization_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    interview_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("interviews.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    reviewer_user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    assigned_by_user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    blind_to_ai_score: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="ASSIGNED", nullable=False)
