from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.evaluation.models import Evaluation
from app.modules.execution.service import serialize_execution_for_candidate
from app.modules.interviews.service import (
    _serialize_interview,
    get_owned_interview,
)
from app.modules.orchestration.event_store import (
    list_interview_events,
    reconstruct_state_from_events,
    verify_interview_event_chain,
)
from app.modules.submissions.models import Submission
from app.modules.transcripts.service import (
    list_transcript,
    verify_transcript_integrity,
)


def build_interview_replay(db: Session, user: User, interview_id: str) -> dict[str, Any]:
    """
    Phase 8.1 Full Interview Replay Reconstruction:
    - Verifies cryptographic event-chain and transcript hashes
    - Reconstructs question progression, state transitions, code versions, execution results,
      AI probes, candidate responses, and score-to-evidence links
    """
    interview = get_owned_interview(db, user, interview_id, allow_recruiter=True)
    iv_serialized = _serialize_interview(db, interview)

    events = list_interview_events(db, interview.id)
    event_integrity = verify_interview_event_chain(db, interview.id)
    reconstructed = reconstruct_state_from_events(events)

    transcript = list_transcript(db, user, interview.id)
    transcript_integrity = verify_transcript_integrity(db, user, interview.id)

    submissions = list(
        db.scalars(
            select(Submission)
            .where(Submission.interview_id == interview.id)
            .order_by(Submission.created_at.asc(), Submission.version_number.asc())
        ).all()
    )
    serialized_subs = [
        {
            "id": s.id,
            "question_id": s.question_id,
            "version_number": s.version_number,
            "mode": s.mode,
            "language": s.language,
            "status": s.status,
            "code_sha256": s.code_sha256,
            "source_code": s.source_code,
            "created_at": s.created_at.isoformat(),
            "execution_result": (
                serialize_execution_for_candidate(s.execution_result).model_dump(mode="json")
                if s.execution_result is not None
                else None
            ),
        }
        for s in submissions
    ]

    latest_eval = db.scalar(
        select(Evaluation)
        .where(Evaluation.interview_id == interview.id)
        .order_by(Evaluation.created_at.desc())
        .limit(1)
    )
    evidence_links = (
        [
            {
                "id": e.id,
                "dimension": e.dimension,
                "evidence_type": e.evidence_type,
                "evidence_ref_id": e.evidence_ref_id,
                "quote": e.quote,
                "rationale": e.rationale,
            }
            for e in latest_eval.evidence_items
        ]
        if latest_eval is not None
        else []
    )

    # Unified chronological timeline sorted by timestamp
    timeline: list[dict[str, Any]] = []
    for ev in events:
        timeline.append(
            {
                "kind": "event",
                "id": ev.id,
                "sequence": ev.sequence,
                "timestamp": ev.created_at.isoformat(),
                "title": ev.event_type,
                "actor": ev.actor,
                "payload": ev.payload,
            }
        )
    for t in transcript:
        timeline.append(
            {
                "kind": "transcript",
                "id": t.id,
                "sequence": t.sequence,
                "timestamp": t.created_at.isoformat(),
                "title": f"{t.speaker.upper()}" + (f" ({t.probe_intent})" if t.probe_intent else ""),
                "speaker": t.speaker,
                "question_id": t.question_id,
                "submission_id": t.submission_id,
                "execution_result_id": t.execution_result_id,
                "content": t.content,
            }
        )
    timeline.sort(key=lambda item: (item["timestamp"], 0 if item["kind"] == "event" else 1, item["sequence"]))

    return {
        "interview": iv_serialized.model_dump(mode="json"),
        "integrity": {
            "event_chain": event_integrity,
            "transcript": transcript_integrity.model_dump(mode="json"),
            "replay_verified": bool(event_integrity["valid"] and transcript_integrity.valid),
        },
        "reconstructed_state": reconstructed,
        "submissions": serialized_subs,
        "transcript": [t.model_dump(mode="json") for t in transcript],
        "evidence_links": evidence_links,
        "timeline": timeline,
    }
