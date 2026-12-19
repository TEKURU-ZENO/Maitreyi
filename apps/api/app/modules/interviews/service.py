from datetime import timedelta, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.middleware import metrics_registry
from app.infrastructure.database.base import utc_now
from app.modules.auth.models import User
from app.modules.execution.models import ExecutionResult
from app.modules.interviews.models import (
    Interview,
    InterviewQuestion,
    MediaConsent,
)
from app.modules.interviews.schemas import (
    InterviewConfigurationRequest,
    InterviewEventResponse,
    InterviewQuestionItem,
    InterviewResponse,
    MediaConsentResponse,
    MediaConsentUpdateRequest,
    SessionRecoveryResponse,
)
from app.modules.orchestration.event_store import (
    append_interview_event,
    list_interview_events,
    verify_interview_event_chain,
)
from app.modules.orchestration.state_machine import (
    TERMINAL_STATES,
    InterviewState,
    validate_state_transition,
)
from app.modules.questions.models import Question, QuestionVersion
from app.modules.submissions.models import Submission, WorkspaceDraft
from app.modules.transcripts.models import TranscriptEntry

ROLE_SKILL_FOCUS: dict[str, list[str]] = {
    "SDE": ["Arrays", "Hash Maps", "Stacks", "Dynamic Programming", "Graphs"],
    "Frontend": ["Strings", "Stacks", "Sliding Window", "Two Pointers"],
    "Backend": ["Hash Maps", "System Design", "Database & SQL", "Queues", "Networking"],
    "Full-Stack": ["Arrays", "Hash Maps", "Database & SQL", "System Design"],
    "AI/ML": ["AI/ML Engineering", "Dynamic Programming", "Arrays", "Heaps"],
    "Data Engineering": ["Database & SQL", "Heaps", "Graphs", "Arrays"],
    "DevOps": ["Operating Systems", "Networking", "System Design"],
    "Cybersecurity": ["Cybersecurity", "Networking", "Strings", "Hash Maps"],
}

TRACK_TOPIC_PREFERENCES: dict[str, list[str]] = {
    "System Design": ["System Design", "Operating Systems", "Networking"],
    "Database": ["Database & SQL", "Hash Maps"],
    "AI/ML": ["AI/ML Engineering", "Dynamic Programming", "Heaps"],
    "Cloud & DevOps": ["Operating Systems", "Networking", "System Design"],
    "Cybersecurity": ["Cybersecurity", "Networking", "Stacks"],
    "Backend": ["System Design", "Database & SQL", "Hash Maps", "Graphs"],
    "Frontend": ["Sliding Window", "Stacks", "Two Pointers", "Tries"],
}


def _as_utc(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _append_event(
    db: Session,
    interview_id: str,
    event_type: str,
    actor: str,
    payload: dict[str, Any],
    idempotency_key: str | None = None,
) -> None:
    append_interview_event(
        db=db,
        interview_id=interview_id,
        event_type=event_type,
        actor=actor,
        payload=payload,
        idempotency_key=idempotency_key,
    )


def compute_remaining_seconds(interview: Interview) -> int | None:
    if interview.expires_at is None or interview.status in TERMINAL_STATES:
        return 0 if interview.status == InterviewState.EXPIRED.value else None
    now = utc_now()
    if interview.status == InterviewState.PAUSED.value and interview.paused_at is not None:
        now = _as_utc(interview.paused_at)
    exp = _as_utc(interview.expires_at)
    return max(0, int((exp - now).total_seconds()))


def check_and_enforce_expiration(db: Session, interview: Interview) -> Interview:
    """Server-authoritative clock check: automatically transitions overdue interviews to EXPIRED."""
    if interview.status in TERMINAL_STATES or interview.status in {
        InterviewState.EXPIRED.value,
        InterviewState.PAUSED.value,
        InterviewState.EVALUATING.value,
    }:
        return interview

    if interview.expires_at is not None and utc_now() >= _as_utc(interview.expires_at):
        prev = interview.status
        interview.status = InterviewState.EXPIRED.value
        append_interview_event(
            db,
            interview.id,
            event_type="interview.expired",
            actor="system",
            payload={"from": prev, "to": InterviewState.EXPIRED.value},
        )
        db.commit()
        db.refresh(interview)
    return interview


def select_adaptive_questions(
    db: Session,
    user: User,
    payload: InterviewConfigurationRequest,
) -> list[tuple[Question, QuestionVersion]]:
    """
    Phase 5.3 Adaptive Question Selector:
    - Honors explicit slug when practicing a specific problem
    - Avoids repeating questions the candidate has already solved (unless pool exhausted)
    - Optimizes topic diversity (max 1 question per topic where possible)
    - Matches role, interview_type, language, and experience/difficulty calibration
    """
    if payload.question_slug:
        q = db.scalar(
            select(Question).where(
                (Question.slug == payload.question_slug) | (Question.code == payload.question_slug),
                Question.is_active.is_(True),
            )
        )
        if q is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Verified question '{payload.question_slug}' not found.",
            )
        qv = db.scalar(
            select(QuestionVersion).where(
                QuestionVersion.question_id == q.id,
                QuestionVersion.version == q.active_version,
            )
        )
        if qv is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Question has no active verified version.",
            )
        return [(q, qv)]

    target_count = (
        1 if payload.duration_minutes == 15
        else (2 if payload.duration_minutes == 30 else (3 if payload.duration_minutes == 45 else 4))
    )

    solved_q_ids = set(
        db.scalars(
            select(Submission.question_id)
            .join(ExecutionResult, ExecutionResult.submission_id == Submission.id)
            .where(
                Submission.user_id == user.id,
                Submission.mode == "submit",
                ExecutionResult.verdict == "ACCEPTED",
            )
        ).all()
    )

    all_active = list(
        db.scalars(
            select(Question).where(Question.is_active.is_(True)).order_by(Question.code.asc())
        ).all()
    )

    preferred_topics = set(TRACK_TOPIC_PREFERENCES.get(payload.interview_type, []))
    role_skills = set(ROLE_SKILL_FOCUS.get(payload.job_role, []))

    scored_pool: list[tuple[float, Question, QuestionVersion]] = []
    for q in all_active:
        qv = db.scalar(
            select(QuestionVersion).where(
                QuestionVersion.question_id == q.id,
                QuestionVersion.version == q.active_version,
            )
        )
        if qv is None or payload.programming_language not in qv.supported_languages:
            continue

        score = 0.0
        if q.difficulty == payload.difficulty:
            score += 40.0
        elif payload.difficulty == "Medium" and q.difficulty in {"Easy", "Hard"}:
            score += 15.0

        q_types = set(qv.interview_types or ["DSA"])
        if payload.interview_type in q_types or payload.interview_type == "Mixed":
            score += 30.0
        if q.topic in preferred_topics:
            score += 25.0
        if role_skills.intersection(set(qv.skills or [])):
            score += 15.0
        if q.id not in solved_q_ids:
            score += 20.0

        scored_pool.append((score, q, qv))

    scored_pool.sort(key=lambda item: (-item[0], item[1].code))

    selected: list[tuple[Question, QuestionVersion]] = []
    used_topics: set[str] = set()
    # First pass: maximize topic diversity
    for _, q, qv in scored_pool:
        if q.topic not in used_topics:
            selected.append((q, qv))
            used_topics.add(q.topic)
        if len(selected) >= target_count:
            break

    # Second pass if more slots remain
    if len(selected) < target_count:
        picked_ids = {q.id for q, _ in selected}
        for _, q, qv in scored_pool:
            if q.id not in picked_ids:
                selected.append((q, qv))
                picked_ids.add(q.id)
            if len(selected) >= target_count:
                break

    if not selected:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No verified questions match the selected language and track.",
        )
    return selected


def _serialize_interview(db: Session, interview: Interview) -> InterviewResponse:
    items: list[InterviewQuestionItem] = []
    for iq in interview.questions:
        q = db.scalar(select(Question).where(Question.id == iq.question_id))
        if q is None:
            continue
        items.append(
            InterviewQuestionItem(
                id=iq.id,
                ordinal=iq.ordinal,
                question_id=q.id,
                question_code=q.code,
                question_slug=q.slug,
                question_title=q.title,
                difficulty=q.difficulty,
                topic=q.topic,
                status=iq.status,
                allocated_seconds=iq.allocated_seconds,
                time_spent_seconds=iq.time_spent_seconds,
                attempts_count=iq.attempts_count,
                skipped=iq.skipped,
            )
        )
    return InterviewResponse(
        id=interview.id,
        user_id=interview.user_id,
        status=interview.status,
        config_snapshot=interview.config_snapshot,
        duration_minutes=interview.duration_minutes,
        active_question_index=interview.active_question_index,
        remaining_seconds=compute_remaining_seconds(interview),
        started_at=interview.started_at,
        expires_at=interview.expires_at,
        completed_at=interview.completed_at,
        created_at=interview.created_at,
        questions=items,
    )


def create_interview(
    db: Session,
    user: User,
    payload: InterviewConfigurationRequest,
    assessment_id: str | None = None,
) -> InterviewResponse:
    selected = select_adaptive_questions(db, user, payload)
    per_q_seconds = max(300, int((payload.duration_minutes * 60) / max(len(selected), 1)))
    immutable_snapshot = {
        "job_role": payload.job_role,
        "experience_level": payload.experience_level,
        "interview_type": payload.interview_type,
        "difficulty": payload.difficulty,
        "programming_language": payload.programming_language,
        "duration_minutes": payload.duration_minutes,
        "allow_ai_assistant": payload.allow_ai_assistant,
        "enable_voice_mode": payload.enable_voice_mode,
        "mapped_skills": ROLE_SKILL_FOCUS.get(payload.job_role, []),
        "question_count": len(selected),
        "per_question_seconds": per_q_seconds,
    }

    interview = Interview(
        user_id=user.id,
        assessment_id=assessment_id,
        status=InterviewState.CREATED.value,
        config_snapshot=immutable_snapshot,
        duration_minutes=payload.duration_minutes,
        active_question_index=0,
    )
    db.add(interview)
    db.flush()

    now = utc_now()
    for idx, (q, qv) in enumerate(selected):
        db.add(
            InterviewQuestion(
                interview_id=interview.id,
                question_id=q.id,
                question_version_id=qv.id,
                ordinal=idx + 1,
                status="ACTIVE" if idx == 0 else "PENDING",
                allocated_seconds=per_q_seconds,
                started_at=now if idx == 0 else None,
            )
        )

    append_interview_event(
        db,
        interview.id,
        event_type="interview.created",
        actor="candidate",
        payload={"config": immutable_snapshot},
    )
    metrics_registry.inc("interviews_created_total")
    db.commit()
    db.refresh(interview)
    return _serialize_interview(db, interview)


def get_owned_interview(db: Session, user: User, interview_id: str, allow_recruiter: bool = False) -> Interview:
    from app.modules.auth.dependencies import is_demo_sandbox_user
    from app.modules.recruiters.models import OrganizationMember, RecruiterAssessment, ReviewerAssignment

    interview = db.scalar(select(Interview).where(Interview.id == interview_id))
    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview session not found.",
        )
    if interview.user_id == user.id:
        return check_and_enforce_expiration(db, interview)

    # Strict Demo Sandbox Tenant Isolation: demo tokens can NEVER read or mutate non-demo interviews
    if is_demo_sandbox_user(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo sandbox credentials are isolated and cannot access other candidates' sessions.",
        )

    if allow_recruiter and user.role == "admin":
        return check_and_enforce_expiration(db, interview)

    if allow_recruiter and user.role in {"recruiter", "reviewer"}:
        # Must either be a member of the organization owning the assessment OR explicitly assigned as reviewer!
        has_org_access = False
        if interview.assessment_id:
            assessment = db.scalar(
                select(RecruiterAssessment).where(RecruiterAssessment.id == interview.assessment_id)
            )
            if assessment is not None:
                member = db.scalar(
                    select(OrganizationMember).where(
                        OrganizationMember.organization_id == assessment.organization_id,
                        OrganizationMember.user_id == user.id,
                    )
                )
                has_org_access = member is not None
        assigned = db.scalar(
            select(ReviewerAssignment).where(
                ReviewerAssignment.interview_id == interview.id,
                ReviewerAssignment.reviewer_user_id == user.id,
            )
        )
        if has_org_access or assigned is not None:
            return check_and_enforce_expiration(db, interview)

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have access to this interview session.",
    )


def list_candidate_interviews(db: Session, user: User) -> list[InterviewResponse]:
    interviews = list(
        db.scalars(
            select(Interview)
            .where(Interview.user_id == user.id)
            .order_by(Interview.created_at.desc())
        ).all()
    )
    return [_serialize_interview(db, check_and_enforce_expiration(db, item)) for item in interviews]


def transition_interview(
    db: Session,
    user: User,
    interview_id: str,
    target_state: InterviewState,
    event_type: str,
    idempotency_key: str | None = None,
    extra_payload: dict[str, Any] | None = None,
) -> InterviewResponse:
    interview = get_owned_interview(db, user, interview_id)
    if interview.status == target_state.value:
        return _serialize_interview(db, interview)

    if not validate_state_transition(interview.status, target_state.value):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Illegal interview state transition from {interview.status} to {target_state.value}.",
        )

    now = utc_now()
    previous_state = interview.status

    if target_state == InterviewState.PAUSED:
        interview.paused_at = now
    elif previous_state == InterviewState.PAUSED.value and interview.paused_at is not None:
        paused_delta = max(0, int((now - _as_utc(interview.paused_at)).total_seconds()))
        interview.total_paused_seconds += paused_delta
        if interview.expires_at is not None:
            interview.expires_at = _as_utc(interview.expires_at) + timedelta(seconds=paused_delta)
        interview.paused_at = None

    interview.status = target_state.value

    if (
        target_state in {InterviewState.INTERVIEW_ACTIVE, InterviewState.CODING, InterviewState.QUESTION_INITIALIZING}
        and interview.started_at is None
    ):
        interview.started_at = now
        interview.expires_at = now + timedelta(minutes=interview.duration_minutes)

    if target_state == InterviewState.COMPLETED:
        interview.completed_at = now
        metrics_registry.inc("interviews_completed_total")

    payload = {"from": previous_state, "to": target_state.value}
    if extra_payload:
        payload.update(extra_payload)

    append_interview_event(
        db,
        interview.id,
        event_type=event_type,
        actor="candidate",
        payload=payload,
        idempotency_key=idempotency_key,
    )
    db.commit()
    db.refresh(interview)
    return _serialize_interview(db, interview)


def advance_or_skip_question(
    db: Session,
    user: User,
    interview_id: str,
    skip: bool = False,
    idempotency_key: str | None = None,
) -> InterviewResponse:
    interview = get_owned_interview(db, user, interview_id)
    if interview.status in TERMINAL_STATES or interview.status == InterviewState.EXPIRED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot progress questions when interview is {interview.status}.",
        )

    questions = list(interview.questions)
    idx = interview.active_question_index
    if idx >= len(questions):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No active question to advance.")

    now = utc_now()
    current_iq = questions[idx]
    if current_iq.started_at is not None:
        current_iq.time_spent_seconds += max(0, int((now - _as_utc(current_iq.started_at)).total_seconds()))
    current_iq.completed_at = now
    current_iq.skipped = skip
    current_iq.status = "SKIPPED" if skip else "COMPLETED"

    next_idx = idx + 1
    if next_idx < len(questions):
        interview.active_question_index = next_idx
        next_iq = questions[next_idx]
        next_iq.status = "ACTIVE"
        next_iq.started_at = now
        interview.status = InterviewState.CODING.value
        append_interview_event(
            db,
            interview.id,
            event_type="question.skipped" if skip else "question.advanced",
            actor="candidate",
            payload={
                "previous_question_index": idx,
                "active_question_index": next_idx,
                "question_id": next_iq.question_id,
                "skipped": skip,
            },
            idempotency_key=idempotency_key,
        )
    else:
        interview.status = InterviewState.QUESTION_COMPLETED.value
        append_interview_event(
            db,
            interview.id,
            event_type="interview.all_questions_finished",
            actor="candidate",
            payload={"from_question_index": idx, "skipped_last": skip, "to": InterviewState.QUESTION_COMPLETED.value},
            idempotency_key=idempotency_key,
        )

    db.commit()
    db.refresh(interview)
    return _serialize_interview(db, interview)


def get_interview_event_log(db: Session, user: User, interview_id: str, after_sequence: int = 0) -> list[InterviewEventResponse]:
    interview = get_owned_interview(db, user, interview_id, allow_recruiter=True)
    rows = list_interview_events(db, interview.id, after_sequence=after_sequence)
    return [
        InterviewEventResponse(
            id=r.id,
            sequence=r.sequence,
            event_type=r.event_type,
            actor=r.actor,
            schema_version=r.schema_version or "1.0",
            idempotency_key=r.idempotency_key,
            prev_hash=r.prev_hash,
            event_hash=r.event_hash or "",
            payload=r.payload or {},
            created_at=r.created_at,
        )
        for r in rows
    ]


def recover_interview_session(db: Session, user: User, interview_id: str) -> SessionRecoveryResponse:
    """Restores full session state across browser refreshes, network drops, or backend restarts (Phase 2.5)."""
    interview = get_owned_interview(db, user, interview_id)
    serialized = _serialize_interview(db, interview)
    lang = str(interview.config_snapshot.get("programming_language", "python"))

    active_slug: str | None = None
    draft_code: str | None = None
    if serialized.questions and 0 <= interview.active_question_index < len(serialized.questions):
        active_q = serialized.questions[interview.active_question_index]
        active_slug = active_q.question_slug
        draft = db.scalar(
            select(WorkspaceDraft).where(
                WorkspaceDraft.user_id == user.id,
                WorkspaceDraft.question_id == active_q.question_id,
                WorkspaceDraft.language == lang,
                WorkspaceDraft.interview_scope == interview.id,
            )
        )
        if draft is not None:
            draft_code = draft.source_code

    events = list_interview_events(db, interview.id)
    last_seq = events[-1].sequence if events else 0
    integrity = verify_interview_event_chain(db, interview.id)
    transcript_count = len(
        list(
            db.scalars(
                select(TranscriptEntry.id).where(TranscriptEntry.interview_id == interview.id)
            ).all()
        )
    )

    return SessionRecoveryResponse(
        interview=serialized,
        server_time=utc_now(),
        remaining_seconds=serialized.remaining_seconds,
        active_question_slug=active_slug,
        restored_draft_code=draft_code,
        restored_language=lang,
        last_event_sequence=last_seq,
        transcript_count=transcript_count,
        event_integrity_valid=bool(integrity["valid"]),
    )


def upsert_media_consent(
    db: Session,
    user: User,
    interview_id: str,
    payload: MediaConsentUpdateRequest,
) -> MediaConsentResponse:
    interview = get_owned_interview(db, user, interview_id)
    row = db.scalar(select(MediaConsent).where(MediaConsent.interview_id == interview.id))
    now = utc_now()
    if row is None:
        row = MediaConsent(
            user_id=user.id,
            interview_id=interview.id,
            voice_enabled=payload.voice_enabled,
            video_enabled=payload.video_enabled,
            recording_consent=payload.recording_consent,
        )
        db.add(row)
    else:
        row.voice_enabled = payload.voice_enabled
        row.video_enabled = payload.video_enabled
        row.recording_consent = payload.recording_consent
        row.revoked_at = None if (payload.voice_enabled or payload.video_enabled or payload.recording_consent) else now

    append_interview_event(
        db,
        interview.id,
        event_type="interview.media_consent_updated",
        actor="candidate",
        payload={
            "voice_enabled": payload.voice_enabled,
            "video_enabled": payload.video_enabled,
            "recording_consent": payload.recording_consent,
        },
    )
    db.commit()
    db.refresh(row)
    return MediaConsentResponse(
        interview_id=interview.id,
        voice_enabled=row.voice_enabled,
        video_enabled=row.video_enabled,
        recording_consent=row.recording_consent,
        revoked_at=row.revoked_at,
    )
