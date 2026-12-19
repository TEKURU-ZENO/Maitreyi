from datetime import timedelta, timezone
import re
import secrets
from typing import Any, Literal

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.database.base import utc_now
from app.modules.auth.dependencies import assert_not_demo_sandbox
from app.modules.auth.models import AuditLog, User
from app.modules.auth.service import record_audit_log
from app.modules.evaluation.models import Evaluation
from app.modules.interviews.models import Interview
from app.modules.interviews.schemas import InterviewConfigurationRequest
from app.modules.interviews.service import create_interview, get_owned_interview
from app.modules.recruiters.models import (
    CandidateInvitation,
    Organization,
    OrganizationMember,
    RecruiterAssessment,
    ReviewerAssignment,
    ReviewerNote,
)

ASSESSMENT_ROLE_TEMPLATES: list[dict[str, Any]] = [
    {
        "template_id": "tmpl-staff-aiml",
        "title": "Staff / Senior AI & LLM Systems Engineer",
        "job_role": "AI/ML",
        "interview_type": "AI/ML",
        "seniority_level": "Senior",
        "difficulty": "Hard",
        "duration_minutes": 60,
        "question_slugs": [
            "causal-scaled-dot-product-attention",
            "lora-low-rank-adapter-forward",
            "hybrid-rag-reciprocal-rank-fusion",
        ],
        "custom_rubric": {
            "functional_correctness": 0.25,
            "problem_solving": 0.20,
            "algorithmic_efficiency": 0.16,
            "technical_understanding": 0.23,
            "code_quality": 0.08,
            "communication": 0.08,
        },
    },
    {
        "template_id": "tmpl-senior-distributed-backend",
        "title": "Senior Distributed Systems & API Platform Engineer",
        "job_role": "Backend",
        "interview_type": "System Design",
        "seniority_level": "Senior",
        "difficulty": "Hard",
        "duration_minutes": 45,
        "question_slugs": [
            "consistent-hashing-ring-router",
            "token-bucket-rate-limiter",
        ],
        "custom_rubric": {
            "functional_correctness": 0.28,
            "problem_solving": 0.20,
            "algorithmic_efficiency": 0.18,
            "technical_understanding": 0.18,
            "code_quality": 0.10,
            "communication": 0.06,
        },
    },
    {
        "template_id": "tmpl-data-streaming",
        "title": "Intermediate Event-Time Data & SQL Analytics Engineer",
        "job_role": "Data Engineering",
        "interview_type": "Data Engineering",
        "seniority_level": "Intermediate",
        "difficulty": "Medium",
        "duration_minutes": 45,
        "question_slugs": [
            "streaming-watermark-tumbling-windows",
        ],
        "custom_rubric": {
            "functional_correctness": 0.32,
            "problem_solving": 0.20,
            "algorithmic_efficiency": 0.15,
            "technical_understanding": 0.18,
            "code_quality": 0.09,
            "communication": 0.06,
        },
    },
    {
        "template_id": "tmpl-frontend-runtime",
        "title": "Frontend Runtime & Keyed Reconciliation Engineer",
        "job_role": "Frontend",
        "interview_type": "Frontend",
        "seniority_level": "Intermediate",
        "difficulty": "Hard",
        "duration_minutes": 45,
        "question_slugs": [
            "keyed-vdom-minimal-dom-moves",
        ],
        "custom_rubric": {
            "functional_correctness": 0.30,
            "problem_solving": 0.20,
            "algorithmic_efficiency": 0.15,
            "technical_understanding": 0.15,
            "code_quality": 0.14,
            "communication": 0.06,
        },
    },
]


class OrganizationCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    plan_tier: Literal["starter", "growth", "enterprise"] = "growth"


class OrganizationMemberAddRequest(BaseModel):
    member_email: str
    member_role: Literal["admin", "recruiter", "reviewer"] = "reviewer"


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


class ReviewerAssignRequest(BaseModel):
    reviewer_email: str
    blind_to_ai_score: bool = True


class ReviewerNoteCreateRequest(BaseModel):
    recommendation: Literal["STRONG_HIRE", "HIRE", "LEAN_HIRE", "NO_HIRE"] = "HIRE"
    notes: str = Field(..., min_length=3, max_length=4000)


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-") or "org"
    return f"{base}-{secrets.token_hex(3)}"


def _require_recruiter(user: User) -> None:
    assert_not_demo_sandbox(user)
    if user.role not in {"recruiter", "reviewer", "admin"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Recruiter or organization admin privileges required.",
        )


def _assert_org_member(
    db: Session,
    user: User,
    org_id: str,
    allowed_member_roles: set[str] | None = None,
) -> Organization:
    assert_not_demo_sandbox(user)
    org = db.scalar(select(Organization).where(Organization.id == org_id))
    if org is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found.")
    if user.role == "admin":
        return org
    member = db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == org.id,
            OrganizationMember.user_id == user.id,
        )
    )
    if member is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this organization.")
    if allowed_member_roles is not None and member.member_role not in allowed_member_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Requires organization member role in {sorted(allowed_member_roles)} (found '{member.member_role}').",
        )
    return org


def list_assessment_templates() -> list[dict[str, Any]]:
    return list(ASSESSMENT_ROLE_TEMPLATES)


def create_organization(db: Session, user: User, payload: OrganizationCreateRequest) -> dict[str, Any]:
    assert_not_demo_sandbox(user, "create recruiter organizations")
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


def add_organization_member(
    db: Session,
    actor: User,
    org_id: str,
    payload: OrganizationMemberAddRequest,
) -> dict[str, Any]:
    org = _assert_org_member(db, actor, org_id, allowed_member_roles={"owner", "admin"})
    target_user = db.scalar(select(User).where(User.email == payload.member_email.strip().lower()))
    if target_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target user account not found.")
    assert_not_demo_sandbox(target_user, "be added to a recruiter organization")

    existing = db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == org.id,
            OrganizationMember.user_id == target_user.id,
        )
    )
    if existing is not None:
        existing.member_role = payload.member_role
        member = existing
    else:
        member = OrganizationMember(
            organization_id=org.id,
            user_id=target_user.id,
            member_role=payload.member_role,
        )
        db.add(member)

    if target_user.role == "candidate":
        target_user.role = "reviewer" if payload.member_role == "reviewer" else "recruiter"

    record_audit_log(
        db,
        action="org.member_upserted",
        resource_type="organization_member",
        actor_user_id=actor.id,
        organization_id=org.id,
        resource_id=target_user.id,
        metadata={"member_role": payload.member_role},
    )
    db.commit()
    return {
        "organization_id": org.id,
        "user_id": target_user.id,
        "email": target_user.email,
        "member_role": member.member_role,
    }


def list_my_organizations(db: Session, user: User) -> list[dict[str, Any]]:
    if user.email.lower() == "founder.demo@maitreyi.ai":
        return []
    memberships = list(
        db.scalars(select(OrganizationMember).where(OrganizationMember.user_id == user.id)).all()
    )
    if not memberships:
        return []
    role_by_org = {m.organization_id: m.member_role for m in memberships}
    orgs = list(db.scalars(select(Organization).where(Organization.id.in_(list(role_by_org.keys())))).all())
    return [
        {
            "id": o.id,
            "name": o.name,
            "slug": o.slug,
            "plan_tier": o.plan_tier,
            "member_role": role_by_org.get(o.id, "recruiter"),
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
    org = _assert_org_member(db, user, org_id, allowed_member_roles={"owner", "admin", "recruiter"})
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


def list_organization_assessments(db: Session, user: User, org_id: str) -> list[dict[str, Any]]:
    _require_recruiter(user)
    org = _assert_org_member(db, user, org_id)
    rows = list(
        db.scalars(
            select(RecruiterAssessment)
            .where(RecruiterAssessment.organization_id == org.id)
            .order_by(RecruiterAssessment.created_at.desc())
        ).all()
    )
    return [
        {
            "id": r.id,
            "organization_id": r.organization_id,
            "title": r.title,
            "job_role": r.job_role,
            "interview_type": r.interview_type,
            "difficulty": r.difficulty,
            "duration_minutes": r.duration_minutes,
            "question_slugs": r.question_slugs,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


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
    _assert_org_member(db, user, assessment.organization_id, allowed_member_roles={"owner", "admin", "recruiter"})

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
    assert_not_demo_sandbox(candidate_user, "accept real organization assessment invitations")
    inv = db.scalar(select(CandidateInvitation).where(CandidateInvitation.invite_token == invite_token))
    now = utc_now()
    if inv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation token not found.")
    exp = inv.expires_at if inv.expires_at.tzinfo else inv.expires_at.replace(tzinfo=timezone.utc)
    if exp < now:
        inv.status = "EXPIRED"
        db.commit()
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Invitation has expired.")
    if inv.status == "ACCEPTED" and inv.interview_id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Invitation has already been accepted.")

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
        dims: dict[str, Any] = {}
        intel_dims: dict[str, Any] = {}
        archetype = None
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
                intel_dims = ev.intelligence_dimensions or {}
                archetype = ev.candidate_archetype
        rows.append(
            {
                "invitation_id": inv.id,
                "candidate_name": inv.candidate_name,
                "candidate_email": inv.candidate_email,
                "interview_id": inv.interview_id,
                "status": iv_status,
                "overall_score": overall,
                "confidence": confidence,
                "candidate_archetype": archetype,
                "dimension_scores": dims,
                "intelligence_dimensions": intel_dims,
            }
        )
    rows.sort(key=lambda r: (-(r["overall_score"] if r["overall_score"] is not None else -1.0)))
    return {
        "assessment_id": assessment.id,
        "organization_id": assessment.organization_id,
        "title": assessment.title,
        "candidates_count": len(rows),
        "candidates": rows,
    }


def assign_independent_reviewer(
    db: Session,
    actor: User,
    interview_id: str,
    payload: ReviewerAssignRequest,
) -> dict[str, Any]:
    _require_recruiter(actor)
    interview = get_owned_interview(db, actor, interview_id, allow_recruiter=True)
    if not interview.assessment_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reviewer assignment requires an organization assessment-linked interview.",
        )
    assessment = db.scalar(select(RecruiterAssessment).where(RecruiterAssessment.id == interview.assessment_id))
    if assessment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    org = _assert_org_member(db, actor, assessment.organization_id, allowed_member_roles={"owner", "admin", "recruiter"})

    reviewer_user = db.scalar(select(User).where(User.email == payload.reviewer_email.strip().lower()))
    if reviewer_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reviewer user not found.")
    _assert_org_member(db, reviewer_user, org.id)

    existing = db.scalar(
        select(ReviewerAssignment).where(
            ReviewerAssignment.interview_id == interview.id,
            ReviewerAssignment.reviewer_user_id == reviewer_user.id,
        )
    )
    if existing is not None:
        existing.blind_to_ai_score = payload.blind_to_ai_score
        assignment = existing
    else:
        assignment = ReviewerAssignment(
            organization_id=org.id,
            interview_id=interview.id,
            reviewer_user_id=reviewer_user.id,
            assigned_by_user_id=actor.id,
            blind_to_ai_score=payload.blind_to_ai_score,
            status="ASSIGNED",
        )
        db.add(assignment)

    record_audit_log(
        db,
        action="reviewer.assigned",
        resource_type="interview",
        actor_user_id=actor.id,
        organization_id=org.id,
        resource_id=interview.id,
        metadata={"reviewer_user_id": reviewer_user.id, "blind_to_ai_score": payload.blind_to_ai_score},
    )
    db.commit()
    db.refresh(assignment)
    return {
        "id": assignment.id,
        "organization_id": assignment.organization_id,
        "interview_id": assignment.interview_id,
        "reviewer_user_id": assignment.reviewer_user_id,
        "blind_to_ai_score": assignment.blind_to_ai_score,
        "status": assignment.status,
    }


def add_reviewer_note(
    db: Session,
    reviewer: User,
    interview_id: str,
    payload: ReviewerNoteCreateRequest,
) -> dict[str, Any]:
    _require_recruiter(reviewer)
    # Enforce strict multi-tenant org/assignment authorization on interview_id!
    interview = get_owned_interview(db, reviewer, interview_id, allow_recruiter=True)

    org_id: str | None = None
    if interview.assessment_id:
        assessment = db.scalar(select(RecruiterAssessment).where(RecruiterAssessment.id == interview.assessment_id))
        if assessment is not None:
            org_id = assessment.organization_id

    assignment = db.scalar(
        select(ReviewerAssignment).where(
            ReviewerAssignment.interview_id == interview.id,
            ReviewerAssignment.reviewer_user_id == reviewer.id,
        )
    )
    if assignment is not None:
        assignment.status = "COMPLETED"

    note = ReviewerNote(
        interview_id=interview.id,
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
        organization_id=org_id,
        resource_id=interview.id,
        metadata={
            "recommendation": payload.recommendation,
            "submitted_under_blind_assignment": bool(assignment and assignment.blind_to_ai_score),
        },
    )
    db.commit()
    db.refresh(note)
    return {
        "id": note.id,
        "interview_id": note.interview_id,
        "reviewer_user_id": note.reviewer_user_id,
        "recommendation": note.recommendation,
        "notes": note.notes,
        "independent_review_completed": assignment is not None,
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


def export_organization_audit_logs(db: Session, user: User, org_id: str) -> dict[str, Any]:
    _require_recruiter(user)
    org = _assert_org_member(db, user, org_id, allowed_member_roles={"owner", "admin"})
    audits = list(
        db.scalars(
            select(AuditLog)
            .where(AuditLog.organization_id == org.id)
            .order_by(AuditLog.created_at.asc())
        ).all()
    )
    return {
        "organization_id": org.id,
        "organization_name": org.name,
        "exported_at": utc_now().isoformat(),
        "total_events": len(audits),
        "events": [
            {
                "id": a.id,
                "action": a.action,
                "actor_user_id": a.actor_user_id,
                "resource_type": a.resource_type,
                "resource_id": a.resource_id,
                "metadata": a.metadata_json,
                "created_at": a.created_at.isoformat(),
            }
            for a in audits
        ],
    }


def get_sso_and_ats_integration_spec(db: Session, user: User, org_id: str) -> dict[str, Any]:
    _require_recruiter(user)
    org = _assert_org_member(db, user, org_id, allowed_member_roles={"owner", "admin"})
    return {
        "organization_id": org.id,
        "sso_architecture": {
            "supported_protocols": ["OIDC (Supabase / Okta / Google Workspace)", "SAML 2.0 via Supabase Enterprise Auth"],
            "jwt_claim_mapping": {"sub": "user.id", "email": "user.email", "org_slug": org.slug},
            "status": "architecture_ready",
        },
        "ats_webhook_contract": {
            "supported_ats_targets": ["Greenhouse Assessment API", "Lever Webhook v1", "Ashby Partner Webhook"],
            "outbound_events": [
                "invitation.accepted",
                "interview.completed",
                "evaluation.report_ready",
                "reviewer.decision_recorded",
            ],
            "signature_header": "X-Maitreyi-Webhook-HMAC-SHA256",
            "status": "contract_defined",
        },
    }
