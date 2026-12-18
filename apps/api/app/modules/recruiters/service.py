from datetime import datetime, timedelta, timezone
import re
import secrets
from typing import Any, Literal

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.database.base import utc_now
from app.modules.auth.models import AuditLog, User
from app.modules.auth.service import record_audit_log
from app.modules.evaluation.models import Evaluation
from app.modules.interviews.models import Interview
from app.modules.interviews.schemas import InterviewConfigurationRequest
from app.modules.interviews.service import create_interview
from app.modules.recruiters.models import (
    CandidateInvitation,
    Organization,
    OrganizationMember,
    RecruiterAssessment,
    ReviewerNote,
)


class OrganizationCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    plan_tier: Literal["starter", "growth", "enterprise"] = "growth"


class AssessmentCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    job_role: str = "SDE"
    interview_type: str = "DSA"
    difficulty: Literal["Easy", "Medium", "Hard"] = "Medium"
    duration_minutes: Literal[15, 30, 45, 60] = 30
    custom_rubric: dict[str, float] = Field(default_factory=dict)
    question_slugs: list[str] = Field(default_factory=list)


class CandidateInviteRequest(BaseModel):
    candidate_email: str
    candidate_name: str = Field(..., min_length=2, max_length=160)
    expires_in_days: int = Field(default=7, ge=1, le=60)


class ReviewerNoteCreateRequest(BaseModel):
    recommendation: Literal["STRONG_HIRE", "HIRE", "LEAN_HIRE", "NO_HIRE"] = "HIRE"
    notes: str = Field(..., min_length=3, max_length=4000)


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-") or "org"
    return f"{base}-{secrets.token_hex(3)}"


def _require_recruiter(user: User) -> None:
    if user.role not in {"recruiter", "reviewer", "admin"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Recruiter or organization admin privileges required.",
        )


def _assert_org_member(db: Session, user: User, org_id: str) -> Organization:
    org = db.scalar(select(Organization).where(Organization.id == org_id))
    if org is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found.")
    member = db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == org.id,
            OrganizationMember.user_id == user.id,
        )
    )
    if member is None and user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this organization.")
    return org


def create_organization(db: Session, user: User, payload: OrganizationCreateRequest) -> dict[str, Any]:
    if user.role == "candidate":
        user.role = "recruiter"
    quotas = {"starter": (5, 100), "growth": (25, 500), "enterprise": (250, 5000)}
    seats, monthly = quotas[payload.plan_tier]
    org = Organization(
        name=payload.name.strip(),
        slug=_slugify(payload.name),
        owner_user_id=user.id,
        plan_tier=payload.plan_tier,
        seat_limit=seats,
        monthly_interview_quota=monthly,
    )
    db.add(org)
    db.flush()
    db.add(
        OrganizationMember(
            organization_id=org.id,
            user_id=user.id,
            member_role="owner",
        )
    )
    record_audit_log(
        db,
        action="org.created",
        resource_type="organization",
        actor_user_id=user.id,
        organization_id=org.id,
        resource_id=org.id,
        metadata={"plan_tier": org.plan_tier},
    )
    db.commit()
    db.refresh(org)
    return {
        "id": org.id,
        "name": org.name,
        "slug": org.slug,
        "plan_tier": org.plan_tier,
        "seat_limit": org.seat_limit,
        "monthly_interview_quota": org.monthly_interview_quota,
        "created_at": org.created_at.isoformat(),
    }


def list_my_organizations(db: Session, user: User) -> list[dict[str, Any]]:
    org_ids = list(
        db.scalars(
            select(OrganizationMember.organization_id).where(OrganizationMember.user_id == user.id)
        ).all()
    )
    if not org_ids:
        return []
    orgs = list(db.scalars(select(Organization).where(Organization.id.in_(org_ids))).all())
    return [
        {
            "id": o.id,
            "name": o.name,
            "slug": o.slug,
            "plan_tier": o.plan_tier,
            "seat_limit": o.seat_limit,
            "monthly_interview_quota": o.monthly_interview_quota,
        }
        for o in orgs
    ]


def create_assessment(
    db: Session,
    user: User,
    org_id: str,
    payload: AssessmentCreateRequest,
) -> dict[str, Any]:
    _require_recruiter(user)
    org = _assert_org_member(db, user, org_id)
    row = RecruiterAssessment(
        organization_id=org.id,
        created_by_user_id=user.id,
        title=payload.title.strip(),
        job_role=payload.job_role,
        interview_type=payload.interview_type,
        difficulty=payload.difficulty,
        duration_minutes=payload.duration_minutes,
        custom_rubric=payload.custom_rubric,
        question_slugs=payload.question_slugs,
    )
    db.add(row)
    record_audit_log(
        db,
        action="assessment.created",
        resource_type="recruiter_assessment",
        actor_user_id=user.id,
        organization_id=org.id,
        resource_id=row.id,
    )
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "organization_id": row.organization_id,
        "title": row.title,
        "job_role": row.job_role,
        "interview_type": row.interview_type,
        "difficulty": row.difficulty,
        "duration_minutes": row.duration_minutes,
        "custom_rubric": row.custom_rubric,
        "question_slugs": row.question_slugs,
    }


def invite_candidate_to_assessment(
    db: Session,
    user: User,
    assessment_id: str,
    payload: CandidateInviteRequest,
) -> dict[str, Any]:
    _require_recruiter(user)
    assessment = db.scalar(select(RecruiterAssessment).where(RecruiterAssessment.id == assessment_id))
    if assessment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    _assert_org_member(db, user, assessment.organization_id)

    token = secrets.token_urlsafe(28)
    inv = CandidateInvitation(
        assessment_id=assessment.id,
        organization_id=assessment.organization_id,
        candidate_email=payload.candidate_email.strip().lower(),
        candidate_name=payload.candidate_name.strip(),
        invite_token=token,
        status="INVITED",
        expires_at=utc_now() + timedelta(days=payload.expires_in_days),
    )
    db.add(inv)
    record_audit_log(
        db,
        action="candidate.invited",
        resource_type="candidate_invitation",
        actor_user_id=user.id,
        organization_id=assessment.organization_id,
        resource_id=inv.id,
        metadata={"candidate_email": inv.candidate_email},
    )
    db.commit()
    db.refresh(inv)
    return {
        "id": inv.id,
        "assessment_id": inv.assessment_id,
        "candidate_email": inv.candidate_email,
        "candidate_name": inv.candidate_name,
        "invite_token": inv.invite_token,
        "status": inv.status,
        "expires_at": inv.expires_at.isoformat(),
    }


def accept_invitation_and_start_session(
    db: Session,
    candidate_user: User,
    invite_token: str,
    programming_language: Literal["python", "javascript", "java", "cpp"] = "python",
) -> dict[str, Any]:
    inv = db.scalar(select(CandidateInvitation).where(CandidateInvitation.invite_token == invite_token))
    now = utc_now()
    if inv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation token not found.")
    exp = inv.expires_at if inv.expires_at.tzinfo else inv.expires_at.replace(tzinfo=timezone.utc)
    if exp < now:
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Invitation has expired.")

    assessment = db.scalar(select(RecruiterAssessment).where(RecruiterAssessment.id == inv.assessment_id))
    if assessment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linked assessment missing.")

    iv = create_interview(
        db=db,
        user=candidate_user,
        payload=InterviewConfigurationRequest(
            job_role=assessment.job_role,  # type: ignore[arg-type]
            experience_level="Junior",
            interview_type=assessment.interview_type,  # type: ignore[arg-type]
            difficulty=assessment.difficulty,  # type: ignore[arg-type]
            programming_language=programming_language,
            duration_minutes=assessment.duration_minutes,  # type: ignore[arg-type]
            question_slug=assessment.question_slugs[0] if assessment.question_slugs else None,
        ),
        assessment_id=assessment.id,
    )
    if assessment.custom_rubric:
        iv_row = db.scalar(select(Interview).where(Interview.id == iv.id))
        if iv_row is not None:
            snap = dict(iv_row.config_snapshot or {})
            snap["custom_rubric"] = assessment.custom_rubric
            iv_row.config_snapshot = snap

    inv.status = "ACCEPTED"
    inv.interview_id = iv.id
    db.commit()
    return {"invitation_id": inv.id, "interview": iv.model_dump(mode="json")}


def compare_assessment_candidates(db: Session, user: User, assessment_id: str) -> dict[str, Any]:
    _require_recruiter(user)
    assessment = db.scalar(select(RecruiterAssessment).where(RecruiterAssessment.id == assessment_id))
    if assessment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    _assert_org_member(db, user, assessment.organization_id)

    invitations = list(
        db.scalars(select(CandidateInvitation).where(CandidateInvitation.assessment_id == assessment.id)).all()
    )
    rows: list[dict[str, Any]] = []
    for inv in invitations:
        overall = None
        confidence = None
        dims = {}
        iv_status = inv.status
        if inv.interview_id:
            iv = db.scalar(select(Interview).where(Interview.id == inv.interview_id))
            if iv:
                iv_status = iv.status
            ev = db.scalar(
                select(Evaluation)
                .where(Evaluation.interview_id == inv.interview_id)
                .order_by(Evaluation.created_at.desc())
                .limit(1)
            )
            if ev:
                overall = ev.overall_score
                confidence = ev.confidence
                dims = ev.dimension_scores or {}
        rows.append(
            {
                "invitation_id": inv.id,
                "candidate_name": inv.candidate_name,
                "candidate_email": inv.candidate_email,
                "interview_id": inv.interview_id,
                "status": iv_status,
                "overall_score": overall,
                "confidence": confidence,
                "dimension_scores": dims,
            }
        )
    rows.sort(key=lambda r: (-(r["overall_score"] if r["overall_score"] is not None else -1.0)))
    return {
        "assessment_id": assessment.id,
        "title": assessment.title,
        "candidates_count": len(rows),
        "candidates": rows,
    }


def add_reviewer_note(
    db: Session,
    reviewer: User,
    interview_id: str,
    payload: ReviewerNoteCreateRequest,
) -> dict[str, Any]:
    _require_recruiter(reviewer)
    note = ReviewerNote(
        interview_id=interview_id,
        reviewer_user_id=reviewer.id,
        recommendation=payload.recommendation,
        notes=payload.notes.strip(),
    )
    db.add(note)
    record_audit_log(
        db,
        action="reviewer.note_added",
        resource_type="interview",
        actor_user_id=reviewer.id,
        resource_id=interview_id,
        metadata={"recommendation": payload.recommendation},
    )
    db.commit()
    db.refresh(note)
    return {
        "id": note.id,
        "interview_id": note.interview_id,
        "reviewer_user_id": note.reviewer_user_id,
        "recommendation": note.recommendation,
        "notes": note.notes,
        "created_at": note.created_at.isoformat(),
    }


def get_organization_analytics_and_audit(db: Session, user: User, org_id: str) -> dict[str, Any]:
    _require_recruiter(user)
    org = _assert_org_member(db, user, org_id)
    assessments = list(db.scalars(select(RecruiterAssessment).where(RecruiterAssessment.organization_id == org.id)).all())
    invites = list(db.scalars(select(CandidateInvitation).where(CandidateInvitation.organization_id == org.id)).all())
    audits = list(
        db.scalars(
            select(AuditLog)
            .where(AuditLog.organization_id == org.id)
            .order_by(AuditLog.created_at.desc())
            .limit(30)
        ).all()
    )
    return {
        "organization": {
            "id": org.id,
            "name": org.name,
            "plan_tier": org.plan_tier,
            "seat_limit": org.seat_limit,
            "monthly_interview_quota": org.monthly_interview_quota,
            "quota_used": sum(1 for i in invites if i.interview_id is not None),
        },
        "assessments_count": len(assessments),
        "invitations_count": len(invites),
        "accepted_invitations": sum(1 for i in invites if i.status == "ACCEPTED"),
        "recent_audit_logs": [
            {
                "id": a.id,
                "action": a.action,
                "actor_user_id": a.actor_user_id,
                "resource_type": a.resource_type,
                "resource_id": a.resource_id,
                "created_at": a.created_at.isoformat(),
            }
            for a in audits
        ],
    }
