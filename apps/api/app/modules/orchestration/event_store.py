import hashlib
import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.messaging.websocket_manager import ws_manager
from app.modules.orchestration.models import InterviewEvent

GENESIS_HASH = "0" * 64


def compute_event_hash(
    interview_id: str,
    sequence: int,
    event_type: str,
    actor: str,
    schema_version: str,
    prev_hash: str,
    payload: dict[str, Any],
) -> str:
    canonical_payload = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    material = f"{interview_id}|{sequence}|{event_type}|{actor}|{schema_version}|{prev_hash}|{canonical_payload}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def append_interview_event(
    db: Session,
    interview_id: str,
    event_type: str,
    actor: str = "system",
    payload: dict[str, Any] | None = None,
    idempotency_key: str | None = None,
    schema_version: str = "1.0",
) -> InterviewEvent:
    """Atomically append a hash-chained event with optional idempotency deduplication and live WS broadcast."""
    safe_payload = payload or {}

    if idempotency_key:
        existing = db.scalar(
            select(InterviewEvent).where(
                InterviewEvent.interview_id == interview_id,
                InterviewEvent.idempotency_key == idempotency_key,
            )
        )
        if existing is not None:
            return existing

    last_event = db.scalar(
        select(InterviewEvent)
        .where(InterviewEvent.interview_id == interview_id)
        .order_by(InterviewEvent.sequence.desc())
        .limit(1)
    )
    next_seq = (last_event.sequence + 1) if last_event else 1
    prev_hash = (last_event.event_hash or GENESIS_HASH) if last_event else GENESIS_HASH

    ev_hash = compute_event_hash(
        interview_id=interview_id,
        sequence=next_seq,
        event_type=event_type,
        actor=actor,
        schema_version=schema_version,
        prev_hash=prev_hash,
        payload=safe_payload,
    )

    event = InterviewEvent(
        interview_id=interview_id,
        sequence=next_seq,
        event_type=event_type,
        actor=actor,
        schema_version=schema_version,
        idempotency_key=idempotency_key,
        prev_hash=prev_hash,
        event_hash=ev_hash,
        payload=safe_payload,
    )
    db.add(event)
    db.flush()

    ws_manager.broadcast_from_sync(
        interview_id,
        {
            "type": event_type,
            "event_id": event.id,
            "sequence": event.sequence,
            "actor": event.actor,
            "payload": safe_payload,
            "event_hash": event.event_hash,
        },
    )
    return event


def list_interview_events(db: Session, interview_id: str, after_sequence: int = 0) -> list[InterviewEvent]:
    return list(
        db.scalars(
            select(InterviewEvent)
            .where(
                InterviewEvent.interview_id == interview_id,
                InterviewEvent.sequence > after_sequence,
            )
            .order_by(InterviewEvent.sequence.asc())
        ).all()
    )


def verify_interview_event_chain(db: Session, interview_id: str) -> dict[str, Any]:
    events = list_interview_events(db, interview_id)
    prev = GENESIS_HASH
    for idx, ev in enumerate(events, start=1):
        if ev.sequence != idx:
            return {
                "valid": False,
                "checked_events": len(events),
                "broken_at_sequence": ev.sequence,
                "reason": f"Non-contiguous sequence number {ev.sequence} (expected {idx}).",
            }
        # Legacy events written before hash-chain initialization have empty event_hash
        if not ev.event_hash:
            prev = GENESIS_HASH
            continue
        expected_hash = compute_event_hash(
            interview_id=interview_id,
            sequence=ev.sequence,
            event_type=ev.event_type,
            actor=ev.actor,
            schema_version=ev.schema_version or "1.0",
            prev_hash=ev.prev_hash or prev,
            payload=ev.payload or {},
        )
        if ev.prev_hash != prev or ev.event_hash != expected_hash:
            return {
                "valid": False,
                "checked_events": len(events),
                "broken_at_sequence": ev.sequence,
                "reason": "Cryptographic hash mismatch detected in event chain.",
            }
        prev = ev.event_hash
    return {
        "valid": True,
        "checked_events": len(events),
        "head_hash": prev if events else GENESIS_HASH,
    }


def reconstruct_state_from_events(events: list[InterviewEvent]) -> dict[str, Any]:
    """Rebuilds session state purely from append-only events (Phase 2.3 & 8.1)."""
    state = "CREATED"
    active_q_index = 0
    submissions_recorded: list[str] = []
    transitions: list[dict[str, Any]] = []
    for ev in events:
        p = ev.payload or {}
        if "to" in p:
            state = p["to"]
            transitions.append({"sequence": ev.sequence, "from": p.get("from"), "to": state})
        if ev.event_type in {"question.advanced", "question.skipped"} and "active_question_index" in p:
            active_q_index = int(p["active_question_index"])
        if ev.event_type == "submission.executed" and "submission_id" in p:
            submissions_recorded.append(str(p["submission_id"]))
    return {
        "reconstructed_status": state,
        "reconstructed_active_question_index": active_q_index,
        "event_count": len(events),
        "submissions_count": len(submissions_recorded),
        "submission_ids": submissions_recorded,
        "state_transitions": transitions,
    }
