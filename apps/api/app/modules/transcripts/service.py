import hashlib
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.messaging.websocket_manager import ws_manager
from app.modules.auth.models import User
from app.modules.execution.models import ExecutionResult
from app.modules.interviews.service import get_owned_interview
from app.modules.orchestration.models import InterviewEvent
from app.modules.questions.models import Question
from app.modules.submissions.models import Submission
from app.modules.transcripts.models import TranscriptEntry
from app.modules.transcripts.schemas import (
    QuestionTranscriptGroup,
    TranscriptEntryResponse,
    TranscriptIntegrityResponse,
)

ALLOWED_SPEAKERS = {"interviewer", "candidate", "system"}


def _compute_entry_hash(
    interview_id: str,
    sequence: int,
    speaker: str,
    content: str,
    question_id: str | None,
    submission_id: str | None,
    execution_result_id: str | None,
) -> str:
    payload = f"{interview_id}|{sequence}|{speaker}|{question_id or ''}|{submission_id or ''}|{execution_result_id or ''}|{content}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _validate_evidence_links(
    db: Session,
    interview_id: str,
    question_id: str | None,
    submission_id: str | None,
    execution_result_id: str | None,
    event_id: str | None,
) -> None:
    if question_id is not None:
        if db.scalar(select(Question.id).where(Question.id == question_id)) is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid question_id reference.")
    if submission_id is not None:
        sub = db.scalar(select(Submission).where(Submission.id == submission_id))
        if sub is None or (sub.interview_id and sub.interview_id != interview_id):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid submission_id reference.")
    if execution_result_id is not None:
        if db.scalar(select(ExecutionResult.id).where(ExecutionResult.id == execution_result_id)) is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid execution_result_id reference.")
    if event_id is not None:
        ev = db.scalar(select(InterviewEvent).where(InterviewEvent.id == event_id))
        if ev is None or ev.interview_id != interview_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid event_id reference.")


def append_transcript_entry(
    db: Session,
    interview_id: str,
    speaker: str,
    content: str,
    question_id: str | None = None,
    submission_id: str | None = None,
    execution_result_id: str | None = None,
    event_id: str | None = None,
    probe_intent: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> TranscriptEntry:
    if speaker not in ALLOWED_SPEAKERS:
        raise ValueError(f"Invalid transcript speaker '{speaker}'.")
    cleaned_content = content.strip()
    if not cleaned_content:
        raise ValueError("Transcript content cannot be empty.")

    _validate_evidence_links(
        db=db,
        interview_id=interview_id,
        question_id=question_id,
        submission_id=submission_id,
        execution_result_id=execution_result_id,
        event_id=event_id,
    )

    last = db.scalar(
        select(TranscriptEntry)
        .where(TranscriptEntry.interview_id == interview_id)
        .order_by(TranscriptEntry.sequence.desc())
        .limit(1)
    )
    next_seq = (last.sequence + 1) if last else 1
    entry_hash = _compute_entry_hash(
        interview_id=interview_id,
        sequence=next_seq,
        speaker=speaker,
        content=cleaned_content,
        question_id=question_id,
        submission_id=submission_id,
        execution_result_id=execution_result_id,
    )

    row = TranscriptEntry(
        interview_id=interview_id,
        question_id=question_id,
        submission_id=submission_id,
        execution_result_id=execution_result_id,
        event_id=event_id,
        sequence=next_seq,
        speaker=speaker,
        probe_intent=probe_intent,
        content=cleaned_content,
        content_hash=entry_hash,
        metadata_json=metadata or {},
    )
    db.add(row)
    db.flush()

    ws_type = (
        "interviewer.message"
        if speaker == "interviewer"
        else ("candidate.message" if speaker == "candidate" else "transcript.system_marker")
    )
    ws_manager.broadcast_from_sync(
        interview_id,
        {
            "type": ws_type,
            "transcript_id": row.id,
            "sequence": row.sequence,
            "speaker": row.speaker,
            "probe_intent": row.probe_intent,
            "question_id": row.question_id,
            "submission_id": row.submission_id,
            "execution_result_id": row.execution_result_id,
            "content": row.content,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        },
    )
    return row


def serialize_transcript_entry(row: TranscriptEntry) -> TranscriptEntryResponse:
    return TranscriptEntryResponse(
        id=row.id,
        interview_id=row.interview_id,
        question_id=row.question_id,
        submission_id=row.submission_id,
        execution_result_id=row.execution_result_id,
        event_id=row.event_id,
        sequence=row.sequence,
        speaker=row.speaker,
        probe_intent=row.probe_intent,
        content=row.content,
        content_hash=row.content_hash or "",
        metadata_json=row.metadata_json or {},
        created_at=row.created_at,
    )


def list_transcript(
    db: Session,
    user: User,
    interview_id: str,
    question_id: str | None = None,
    speaker: str | None = None,
    search_query: str | None = None,
) -> list[TranscriptEntryResponse]:
    interview = get_owned_interview(db, user, interview_id, allow_recruiter=True)
    stmt = (
        select(TranscriptEntry)
        .where(TranscriptEntry.interview_id == interview.id)
        .order_by(TranscriptEntry.sequence.asc())
    )
    if question_id:
        stmt = stmt.where(TranscriptEntry.question_id == question_id)
    if speaker:
        stmt = stmt.where(TranscriptEntry.speaker == speaker)

    rows = list(db.scalars(stmt).all())
    if search_query:
        needle = search_query.strip().lower()
        rows = [r for r in rows if needle in r.content.lower()]

    return [serialize_transcript_entry(r) for r in rows]


def group_transcript_by_question(
    db: Session,
    user: User,
    interview_id: str,
) -> list[QuestionTranscriptGroup]:
    entries = list_transcript(db, user, interview_id)
    groups: list[QuestionTranscriptGroup] = []
    index_by_qid: dict[str | None, QuestionTranscriptGroup] = {}
    for entry in entries:
        grp = index_by_qid.get(entry.question_id)
        if grp is None:
            grp = QuestionTranscriptGroup(question_id=entry.question_id, entries=[])
            index_by_qid[entry.question_id] = grp
            groups.append(grp)
        grp.entries.append(entry)
    return groups


def verify_transcript_integrity(db: Session, user: User, interview_id: str) -> TranscriptIntegrityResponse:
    interview = get_owned_interview(db, user, interview_id, allow_recruiter=True)
    rows = list(
        db.scalars(
            select(TranscriptEntry)
            .where(TranscriptEntry.interview_id == interview.id)
            .order_by(TranscriptEntry.sequence.asc())
        ).all()
    )
    for expected_seq, r in enumerate(rows, start=1):
        if r.sequence != expected_seq:
            return TranscriptIntegrityResponse(
                interview_id=interview.id,
                valid=False,
                entry_count=len(rows),
                reason=f"Broken transcript sequence at {r.sequence} (expected {expected_seq}).",
            )
        if r.content_hash:
            computed = _compute_entry_hash(
                interview_id=interview.id,
                sequence=r.sequence,
                speaker=r.speaker,
                content=r.content,
                question_id=r.question_id,
                submission_id=r.submission_id,
                execution_result_id=r.execution_result_id,
            )
            if computed != r.content_hash:
                return TranscriptIntegrityResponse(
                    interview_id=interview.id,
                    valid=False,
                    entry_count=len(rows),
                    reason=f"Content hash tampering detected at transcript sequence {r.sequence}.",
                )
    return TranscriptIntegrityResponse(
        interview_id=interview.id,
        valid=True,
        entry_count=len(rows),
    )


def export_transcript_markdown(db: Session, user: User, interview_id: str) -> str:
    entries = list_transcript(db, user, interview_id)
    lines = [
        f"# MAITREYI Interview Transcript (`{interview_id}`)",
        "",
        f"Total recorded turns & markers: **{len(entries)}**",
        "",
        "---",
        "",
    ]
    for e in entries:
        badge = e.speaker.upper()
        refs = []
        if e.question_id:
            refs.append(f"question={e.question_id[:8]}")
        if e.submission_id:
            refs.append(f"submission={e.submission_id[:8]}")
        if e.execution_result_id:
            refs.append(f"exec={e.execution_result_id[:8]}")
        if e.probe_intent:
            refs.append(f"intent={e.probe_intent}")
        ref_str = f" _({', '.join(refs)})_" if refs else ""
        lines.append(f"### [{e.sequence:03d}] {badge} · {e.created_at.isoformat()}{ref_str}")
        lines.append("")
        lines.append(e.content)
        lines.append("")
    return "\n".join(lines)
