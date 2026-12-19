from datetime import datetime, timedelta, timezone
import hashlib
import json
import secrets
from typing import Any

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.database.base import utc_now
from app.modules.auth.models import User
from app.modules.evaluation.service import (
    evaluate_interview_session,
    get_interview_evaluation,
)
from app.modules.integrity.service import summarize_interview_integrity
from app.modules.interviews.service import get_owned_interview
from app.modules.questions.models import Question, QuestionVersion
from app.modules.reports.models import Report, ReportShare
from app.modules.reports.pdf_exporter import build_report_pdf_bytes
from app.modules.submissions.models import Submission


class ShareReportCreateRequest(BaseModel):
    candidate_consent: bool = Field(..., description="Explicit candidate consent required to generate share link.")
    expires_in_hours: int = Field(default=72, ge=1, le=720)


class ShareReportResponse(BaseModel):
    share_token: str
    interview_id: str
    expires_at: datetime
    candidate_consent: bool


class ReportResponse(BaseModel):
    id: str
    interview_id: str
    report_version: str
    integrity_sha256: str
    payload: dict[str, Any]
    created_at: datetime


def _as_utc(dt):
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def generate_or_get_report(
    db: Session,
    user: User,
    interview_id: str,
    regenerate: bool = False,
) -> ReportResponse:
    interview = get_owned_interview(db, user, interview_id, allow_recruiter=True)
    existing = db.scalar(select(Report).where(Report.interview_id == interview.id))
    if existing is not None and not regenerate:
        return ReportResponse(
            id=existing.id,
            interview_id=existing.interview_id,
            report_version=existing.report_version,
            integrity_sha256=existing.integrity_sha256 or "",
            payload=existing.payload or {},
            created_at=existing.created_at,
        )

    try:
        ev = get_interview_evaluation(db, user, interview.id)
    except HTTPException:
        ev = evaluate_interview_session(db, user, interview.id, force_recompute=True)

    if regenerate:
        ev = evaluate_interview_session(db, user, interview.id, force_recompute=True)

    submissions = list(
        db.scalars(
            select(Submission)
            .where(Submission.interview_id == interview.id)
            .order_by(Submission.version_number.asc())
        ).all()
    )

    question_breakdown: list[dict[str, Any]] = []
    skill_scores_acc: dict[str, list[float]] = {}

    for iq in interview.questions:
        q = db.scalar(select(Question).where(Question.id == iq.question_id))
        qv = db.scalar(select(QuestionVersion).where(QuestionVersion.id == iq.question_version_id))
        if q is None or qv is None:
            continue
        q_subs = [s for s in submissions if s.question_id == q.id and s.execution_result is not None]
        best = max(q_subs, key=lambda s: s.execution_result.passed_count) if q_subs else None
        er = best.execution_result if best else None
        q_score = (
            round((er.passed_count / max(er.total_count, 1)) * 100.0, 1)
            if er
            else 0.0
        )
        for sk in qv.skills or [q.topic]:
            skill_scores_acc.setdefault(sk, []).append(q_score)

        question_breakdown.append(
            {
                "question_id": q.id,
                "code": q.code,
                "slug": q.slug,
                "title": q.title,
                "topic": q.topic,
                "difficulty": q.difficulty,
                "status": iq.status,
                "skipped": iq.skipped,
                "attempts_count": len(q_subs),
                "time_spent_seconds": iq.time_spent_seconds,
                "allocated_seconds": iq.allocated_seconds,
                "verdict": er.verdict if er else "NOT_SUBMITTED",
                "passed_count": er.passed_count if er else 0,
                "total_count": er.total_count if er else 0,
                "runtime_ms": er.runtime_ms if er else 0.0,
                "question_score": q_score,
            }
        )

    skill_breakdown = {
        sk: round(sum(vals) / len(vals), 1)
        for sk, vals in sorted(skill_scores_acc.items())
    }

    total_allocated = sum(iq.allocated_seconds for iq in interview.questions) or (interview.duration_minutes * 60)
    total_spent = sum(iq.time_spent_seconds for iq in interview.questions)
    time_mgmt_score = (
        90.0
        if total_spent <= total_allocated and ev.overall_score >= 60.0
        else (75.0 if total_spent <= total_allocated else 55.0)
    )

    cfg = interview.config_snapshot or {}
    integrity_context = summarize_interview_integrity(db, interview.id)
    payload: dict[str, Any] = {
        "interview_id": interview.id,
        "generated_at": utc_now().isoformat(),
        "methodology_disclosure": (
            "MAITREYI assessments measure observable technical performance against an explicit role rubric "
            "and 6 Intelligence Dimensions combining deterministic execution, adaptation, AI fluency, and transcript evidence."
        ),
        "summary": {
            "overall_score": ev.overall_score,
            "deterministic_score": ev.deterministic_score,
            "reasoning_score": ev.reasoning_score,
            "communication_score": ev.communication_score,
            "time_management_score": time_mgmt_score,
            "confidence": ev.confidence,
            "assisted_ratio": ev.assisted_ratio,
            "candidate_archetype": ev.candidate_archetype,
            "is_overridden": ev.is_overridden,
            "job_role": cfg.get("job_role", "SDE"),
            "experience_level": cfg.get("experience_level", "Fresher"),
            "interview_type": cfg.get("interview_type", "DSA"),
            "difficulty": cfg.get("difficulty", "Easy"),
            "programming_language": cfg.get("programming_language", "python"),
        },
        "dimension_scores": ev.dimension_scores,
        "intelligence_dimensions": ev.intelligence_dimensions,
        "intelligence_evidence": ev.intelligence_evidence,
        "deterministic_metrics": ev.deterministic_metrics,
        "model_judgments": ev.model_judgments,
        "ai_attribution": ev.ai_attribution,
        "rubric_weights": ev.rubric_weights,
        "skill_breakdown": skill_breakdown,
        "question_breakdown": question_breakdown,
        "integrity_summary": integrity_context,
        "strengths": ev.strengths,
        "weaknesses": ev.weaknesses,
        "recommendations": ev.recommendations,
        "missing_evidence": ev.missing_evidence,
        "contradictory_evidence": ev.contradictory_evidence,
        "evidence_references": [item.model_dump() for item in ev.evidence_items],
    }

    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    if existing is None:
        report = Report(
            interview_id=interview.id,
            report_version="3.0",
            integrity_sha256=digest,
            payload=payload,
        )
        db.add(report)
    else:
        report = existing
        report.report_version = "3.0"
        report.integrity_sha256 = digest
        report.payload = payload

    db.commit()
    db.refresh(report)
    return ReportResponse(
        id=report.id,
        interview_id=report.interview_id,
        report_version=report.report_version,
        integrity_sha256=report.integrity_sha256,
        payload=report.payload,
        created_at=report.created_at,
    )


def export_report_pdf(db: Session, user: User, interview_id: str) -> bytes:
    rep = generate_or_get_report(db, user, interview_id)
    return build_report_pdf_bytes(rep.payload)


def create_shareable_report_link(
    db: Session,
    user: User,
    interview_id: str,
    payload: ShareReportCreateRequest,
) -> ShareReportResponse:
    if not payload.candidate_consent:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit candidate consent is required to share an assessment report.",
        )
    interview = get_owned_interview(db, user, interview_id)
    rep = generate_or_get_report(db, user, interview.id)
    token = secrets.token_urlsafe(32)
    share = ReportShare(
        report_id=rep.id,
        interview_id=interview.id,
        user_id=user.id,
        share_token=token,
        candidate_consent=True,
        expires_at=utc_now() + timedelta(hours=payload.expires_in_hours),
    )
    db.add(share)
    db.commit()
    db.refresh(share)
    return ShareReportResponse(
        share_token=share.share_token,
        interview_id=share.interview_id,
        expires_at=share.expires_at,
        candidate_consent=share.candidate_consent,
    )


def revoke_shareable_report_link(db: Session, user: User, share_token: str) -> None:
    share = db.scalar(select(ReportShare).where(ReportShare.share_token == share_token))
    if share is None or share.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Share link not found.")
    share.revoked_at = utc_now()
    db.commit()


def read_shared_report(db: Session, share_token: str) -> ReportResponse:
    share = db.scalar(select(ReportShare).where(ReportShare.share_token == share_token))
    now = utc_now()
    if share is None or share.revoked_at is not None or not share.candidate_consent or _as_utc(share.expires_at) < now:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shared report link is invalid, expired, or revoked.",
        )
    report = db.scalar(select(Report).where(Report.id == share.report_id))
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    return ReportResponse(
        id=report.id,
        interview_id=report.interview_id,
        report_version=report.report_version,
        integrity_sha256=report.integrity_sha256,
        payload=report.payload,
        created_at=report.created_at,
    )
