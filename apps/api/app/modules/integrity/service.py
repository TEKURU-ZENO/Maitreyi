from collections import Counter
from typing import Any, Literal

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.infrastructure.database.base import utc_now
from app.modules.assistant.models import CodeProvenanceRecord
from app.modules.auth.models import User
from app.modules.auth.service import record_audit_log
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
    "audio_video_fallback",
]


class IntegritySignalInput(BaseModel):
    signal_type: SignalTypeLiteral
    question_id: str | None = None
    client_sequence: int | None = Field(default=None, ge=0)
    client_timestamp_ms: int | None = None
    details: dict[str, Any] = Field(default_factory=dict)


def get_privacy_and_retention_disclosure() -> dict[str, Any]:
    settings = get_settings()
    return {
        "retention_days": settings.data_retention_days,
        "scoring_impact_weight": 0.0,
        "zero_automatic_penalty_guarantee": (
            "Integrity and browser focus telemetry NEVER deduct points from functional, reasoning, "
            "or overall evaluation scores. Signals are presented solely as contextual metadata."
        ),
        "telemetry_trust_taxonomy": {
            "UNVERIFIED_CLIENT_TELEMETRY": (
                "Submitted by the candidate's browser (tab_hidden, window_blur, large_paste). "
                "Can be suppressed or altered by modified clients; never treated as standalone proof."
            ),
            "SERVER_AUTHORITATIVE": (
                "Recorded directly by MAITREYI backend services (versioned code submissions, "
                "isolated test verdicts, AI assistant interactions, and consent state transitions)."
            ),
        },
        "candidate_rights": [
            "Revoke microphone, camera, or recording consent at any point during or after a session.",
            "Export complete personal profile, transcripts, submissions, and scorecards via GET /api/v1/candidates/me/export.",
            "Permanently erase account and associated records via DELETE /api/v1/candidates/me.",
        ],
    }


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

    # Server-side sequence monotonicity & clock-skew validation (Phase 6)
    anomaly_flag: str | None = None
    if payload.client_sequence is not None:
        max_prev_seq = db.scalar(
            select(func.max(IntegritySignalEvent.client_sequence)).where(
                IntegritySignalEvent.interview_id == interview.id,
                IntegritySignalEvent.origin == "client_browser_untrusted",
            )
        )
        if max_prev_seq is not None and payload.client_sequence <= max_prev_seq:
            anomaly_flag = "sequence_non_monotonic"

    if payload.client_timestamp_ms is not None and anomaly_flag is None:
        server_ms = int(utc_now().timestamp() * 1000)
        if abs(server_ms - payload.client_timestamp_ms) > 120_000:
            anomaly_flag = "client_clock_skew_exceeded_120s"

    row = IntegritySignalEvent(
        interview_id=interview.id,
        user_id=user.id,
        question_id=payload.question_id,
        signal_type=payload.signal_type,
        severity=severity,
        origin="client_browser_untrusted",
        trust_level="UNVERIFIED_CLIENT_TELEMETRY",
        client_sequence=payload.client_sequence,
        anomaly_flag=anomaly_flag,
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
        "origin": row.origin,
        "trust_level": row.trust_level,
        "client_sequence": row.client_sequence,
        "anomaly_flag": row.anomaly_flag,
        "created_at": row.created_at.isoformat(),
    }


def revoke_interview_media_consent(
    db: Session,
    user: User,
    interview_id: str,
) -> dict[str, Any]:
    interview = get_owned_interview(db, user, interview_id)
    consent = db.scalar(select(MediaConsent).where(MediaConsent.interview_id == interview.id))
    if consent is None:
        consent = MediaConsent(
            interview_id=interview.id,
            user_id=user.id,
            voice_enabled=False,
            video_enabled=False,
            recording_consent=False,
        )
        db.add(consent)
    else:
        consent.voice_enabled = False
        consent.video_enabled = False
        consent.recording_consent = False

    db.add(
        IntegritySignalEvent(
            interview_id=interview.id,
            user_id=user.id,
            signal_type="consent_revoked",
            severity="info",
            origin="server_consent_verified",
            trust_level="SERVER_AUTHORITATIVE",
            details_json={"revoked_at": utc_now().isoformat()},
        )
    )
    record_audit_log(
        db,
        action="privacy.media_consent_revoked",
        resource_type="interview",
        actor_user_id=user.id,
        resource_id=interview.id,
    )
    db.commit()
    return {
        "interview_id": interview.id,
        "voice_enabled": False,
        "video_enabled": False,
        "recording_consent": False,
        "status": "CONSENT_REVOKED",
        "retention_policy_days": get_settings().data_retention_days,
    }


def summarize_interview_integrity(db: Session, interview_id: str) -> dict[str, Any]:
    """
    Phase 6 Privacy-Conscious Integrity Intelligence:
    Explicitly separates `SERVER_AUTHORITATIVE` execution/provenance records from
    `UNVERIFIED_CLIENT_TELEMETRY` browser events, with zero automatic score penalty.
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
    trust_counts: Counter[str] = Counter(ev.trust_level for ev in events)
    anomalies = [ev.anomaly_flag for ev in events if ev.anomaly_flag]
    review_notes: list[str] = []

    if counts["large_paste"] > 0:
        review_notes.append(
            f"{counts['large_paste']} client-reported large paste event(s) [UNVERIFIED_CLIENT_TELEMETRY]—correlate with server-authoritative follow-up defense."
        )
    if counts["tab_hidden"] + counts["window_blur"] >= 4:
        review_notes.append(
            f"{counts['tab_hidden'] + counts['window_blur']} client-reported focus switches [UNVERIFIED_CLIENT_TELEMETRY] logged during session."
        )
    if anomalies:
        review_notes.append(
            f"{len(anomalies)} client telemetry sequence/clock anomaly flag(s) observed ({sorted(set(anomalies))})."
        )

    if len(submissions) == 1 and submissions[0].status == "ACCEPTED" and len(submissions[0].source_code.splitlines()) >= 18:
        review_notes.append(
            "[SERVER_AUTHORITATIVE] Single-shot complex accepted submission without intermediate runs—verify conceptual ownership via follow-up transcript."
        )
    elif len(submissions) >= 2:
        verdicts = [s.status for s in submissions]
        review_notes.append(
            f"[SERVER_AUTHORITATIVE] Iterative progression across {len(submissions)} versioned submissions ({' -> '.join(verdicts[:5])})."
        )

    ind_count = sum(1 for p in provenance if p.source_type == "INDEPENDENT")
    ai_count = len(provenance) - ind_count

    return {
        "policy_disclosure": (
            "Client-reported browser signals are tagged UNVERIFIED_CLIENT_TELEMETRY (modifiable by client browsers) "
            "and carry 0.0 weight in score calculation. Server-recorded submissions, execution verdicts, and AI assistant "
            "interactions are tagged SERVER_AUTHORITATIVE."
        ),
        "scoring_impact_weight": 0.0,
        "retention_days": get_settings().data_retention_days,
        "signal_counts": dict(counts),
        "signals_by_trust_level": {
            "UNVERIFIED_CLIENT_TELEMETRY": trust_counts.get("UNVERIFIED_CLIENT_TELEMETRY", 0),
            "SERVER_AUTHORITATIVE": trust_counts.get("SERVER_AUTHORITATIVE", 0) + len(submissions) + len(provenance),
        },
        "sequence_or_clock_anomalies": anomalies,
        "total_signals": len(events),
        "submission_versions_count": len(submissions),
        "provenance_breakdown": {
            "trust_level": "SERVER_AUTHORITATIVE",
            "independent_submissions": ind_count,
            "ai_assisted_submissions": ai_count,
        },
        "media_consent": {
            "trust_level": "SERVER_AUTHORITATIVE",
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
                "origin": ev.origin,
                "trust_level": ev.trust_level,
                "client_sequence": ev.client_sequence,
                "anomaly_flag": ev.anomaly_flag,
                "details": ev.details_json,
                "timestamp": ev.created_at.isoformat(),
            }
            for ev in events[:40]
        ],
    }
