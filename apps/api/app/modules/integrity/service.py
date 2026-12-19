from collections import Counter
from typing import Any, Literal

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.assistant.models import CodeProvenanceRecord
from app.modules.auth.models import User
from app.modules.integrity.models import IntegritySignalEvent
from app.modules.interviews.models import MediaConsent
from app.modules.interviews.service import get_owned_interview
from app.modules.submissions.models import Submission

SignalTypeLiteral = Literal[
    "tab_hidden",
    "window_blur",
    "large_paste",
    "rapid_code_jump",
    "network_reconnect",
    "voice_turn_recorded",
]


class IntegritySignalInput(BaseModel):
    signal_type: SignalTypeLiteral
    question_id: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)


def record_integrity_signal(
    db: Session,
    user: User,
    interview_id: str,
    payload: IntegritySignalInput,
) -> dict[str, Any]:
    interview = get_owned_interview(db, user, interview_id)
    chars_pasted = int(payload.details.get("char_delta", 0))
    if payload.signal_type == "large_paste" and chars_pasted >= 300:
        severity = "review_worthy"
    elif payload.signal_type in {"tab_hidden", "window_blur", "large_paste"}:
        severity = "context_note"
    else:
        severity = "info"

    row = IntegritySignalEvent(
        interview_id=interview.id,
        user_id=user.id,
        question_id=payload.question_id,
        signal_type=payload.signal_type,
        severity=severity,
        details_json=payload.details,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "interview_id": row.interview_id,
        "signal_type": row.signal_type,
        "severity": row.severity,
        "created_at": row.created_at.isoformat(),
    }


def summarize_interview_integrity(db: Session, interview_id: str) -> dict[str, Any]:
    """
    Phase D Privacy-Conscious Integrity Intelligence:
    Presents objective work-pattern, edit-cadence, focus, consent, and provenance evidence
    to reviewers WITHOUT automatically equating focus shifts or pastes with cheating.
    """
    events = list(
        db.scalars(
            select(IntegritySignalEvent)
            .where(IntegritySignalEvent.interview_id == interview_id)
            .order_by(IntegritySignalEvent.created_at.asc())
        ).all()
    )
    submissions = list(
        db.scalars(
            select(Submission)
            .where(Submission.interview_id == interview_id)
            .order_by(Submission.version_number.asc())
        ).all()
    )
    provenance = list(
        db.scalars(
            select(CodeProvenanceRecord).where(CodeProvenanceRecord.interview_id == interview_id)
        ).all()
    )
    consent = db.scalar(select(MediaConsent).where(MediaConsent.interview_id == interview_id))

    counts: Counter[str] = Counter(ev.signal_type for ev in events)
    review_notes: list[str] = []

    if counts["large_paste"] > 0:
        review_notes.append(
            f"{counts['large_paste']} large external paste event(s) observed—correlate with candidate's verbal explanation of the pasted block."
        )
    if counts["tab_hidden"] + counts["window_blur"] >= 4:
        review_notes.append(
            f"{counts['tab_hidden'] + counts['window_blur']} tab/focus switches logged during session (interpret alongside question discussion context)."
        )

    # Submission cadence analysis
    if len(submissions) == 1 and submissions[0].status == "ACCEPTED" and len(submissions[0].source_code.splitlines()) >= 18:
        review_notes.append(
            "Single-shot complex accepted submission without intermediate test runs—verify conceptual ownership via follow-up transcript."
        )
    elif len(submissions) >= 2:
        verdicts = [s.status for s in submissions]
        review_notes.append(
            f"Iterative engineering progression across {len(submissions)} versioned submissions ({' -> '.join(verdicts[:5])})."
        )

    ind_count = sum(1 for p in provenance if p.source_type == "INDEPENDENT")
    ai_count = len(provenance) - ind_count

    return {
        "policy_disclosure": (
            "Integrity signals provide objective work-pattern and provenance context for human reviewers. "
            "Focus shifts or pastes are never automatically classified as misconduct."
        ),
        "signal_counts": dict(counts),
        "total_signals": len(events),
        "submission_versions_count": len(submissions),
        "provenance_breakdown": {
            "independent_submissions": ind_count,
            "ai_assisted_submissions": ai_count,
        },
        "media_consent": {
            "voice_enabled": bool(consent.voice_enabled) if consent else False,
            "video_enabled": bool(consent.video_enabled) if consent else False,
            "recording_consent": bool(consent.recording_consent) if consent else False,
        },
        "reviewer_context_notes": review_notes,
        "timeline": [
            {
                "id": ev.id,
                "signal_type": ev.signal_type,
                "severity": ev.severity,
                "details": ev.details_json,
                "timestamp": ev.created_at.isoformat(),
            }
            for ev in events[:40]
        ],
    }
