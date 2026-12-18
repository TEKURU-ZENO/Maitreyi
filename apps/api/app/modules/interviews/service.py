from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.infrastructure.database.base import utc_now
from app.modules.auth.models import User
from app.modules.interviews.models import Interview, InterviewQuestion
from app.modules.interviews.schemas import (
    InterviewConfigurationRequest,
    InterviewQuestionItem,
    InterviewResponse,
)
from app.modules.orchestration.models import InterviewEvent
from app.modules.orchestration.state_machine import (
    InterviewState,
    validate_state_transition,
)
from app.modules.questions.models import Question, QuestionVersion

ROLE_SKILL_FOCUS: dict[str, list[str]] = {
    "SDE": ["Arrays", "Hash Maps", "Stacks", "Dynamic Programming"],
    "Frontend": ["Strings", "Stacks", "Arrays"],
    "Backend": ["Hash Maps", "Arrays", "Queues"],
    "AI/ML": ["Arrays", "Dynamic Programming", "Hash Maps"],
}


def _append_event(
    db: Session,
    interview_id: str,
    event_type: str,
    actor: str,
    payload: dict,
) -> None:
    max_seq = (
        db.scalar(
            select(func.max(InterviewEvent.sequence)).where(
                InterviewEvent.interview_id == interview_id
            )
        )
        or 0
    )
    db.add(
        InterviewEvent(
            interview_id=interview_id,
            sequence=int(max_seq) + 1,
            event_type=event_type,
            actor=actor,
            payload=payload,
        )
    )


def _select_questions_for_config(
    db: Session,
    payload: InterviewConfigurationRequest,
) -> list[tuple[Question, QuestionVersion]]:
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

    target_count = 1 if payload.duration_minutes == 15 else (2 if payload.duration_minutes == 30 else 3)
    matching_questions = list(
        db.scalars(
            select(Question)
            .where(Question.is_active.is_(True), Question.difficulty == payload.difficulty)
            .order_by(Question.code.asc())
        ).all()
    )
    if len(matching_questions) < target_count:
        fallback_questions = list(
            db.scalars(
                select(Question)
                .where(Question.is_active.is_(True))
                .order_by(Question.code.asc())
            ).all()
        )
        seen_ids = {q.id for q in matching_questions}
        for fq in fallback_questions:
            if fq.id not in seen_ids:
                matching_questions.append(fq)
                seen_ids.add(fq.id)
            if len(matching_questions) >= target_count:
                break

    selected: list[tuple[Question, QuestionVersion]] = []
    for q in matching_questions[:target_count]:
        qv = db.scalar(
            select(QuestionVersion).where(
                QuestionVersion.question_id == q.id,
                QuestionVersion.version == q.active_version,
            )
        )
        if qv and payload.programming_language in qv.supported_languages:
            selected.append((q, qv))

    if not selected:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No verified questions match the selected language and difficulty.",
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
            )
        )
    return InterviewResponse(
        id=interview.id,
        user_id=interview.user_id,
        status=interview.status,
        config_snapshot=interview.config_snapshot,
        duration_minutes=interview.duration_minutes,
        active_question_index=interview.active_question_index,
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
) -> InterviewResponse:
    selected = _select_questions_for_config(db, payload)
    immutable_snapshot = {
        "job_role": payload.job_role,
        "experience_level": payload.experience_level,
        "interview_type": payload.interview_type,
        "difficulty": payload.difficulty,
        "programming_language": payload.programming_language,
        "duration_minutes": payload.duration_minutes,
        "mapped_skills": ROLE_SKILL_FOCUS.get(payload.job_role, []),
        "question_count": len(selected),
    }

    interview = Interview(
        user_id=user.id,
        status=InterviewState.CREATED.value,
        config_snapshot=immutable_snapshot,
        duration_minutes=payload.duration_minutes,
        active_question_index=0,
    )
    db.add(interview)
    db.flush()

    for idx, (q, qv) in enumerate(selected):
        db.add(
            InterviewQuestion(
                interview_id=interview.id,
                question_id=q.id,
                question_version_id=qv.id,
                ordinal=idx + 1,
                status="ACTIVE" if idx == 0 else "PENDING",
            )
        )

    _append_event(
        db,
        interview.id,
        event_type="interview.created",
        actor="candidate",
        payload={"config": immutable_snapshot},
    )
    db.commit()
    db.refresh(interview)
    return _serialize_interview(db, interview)


def get_owned_interview(db: Session, user: User, interview_id: str) -> Interview:
    interview = db.scalar(select(Interview).where(Interview.id == interview_id))
    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview session not found.",
        )
    if interview.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this interview session.",
        )
    return interview


def list_candidate_interviews(db: Session, user: User) -> list[InterviewResponse]:
    interviews = list(
        db.scalars(
            select(Interview)
            .where(Interview.user_id == user.id)
            .order_by(Interview.created_at.desc())
        ).all()
    )
    return [_serialize_interview(db, item) for item in interviews]


def transition_interview(
    db: Session,
    user: User,
    interview_id: str,
    target_state: InterviewState,
    event_type: str,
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
    interview.status = target_state.value

    if target_state in {InterviewState.INTERVIEW_ACTIVE, InterviewState.CODING} and interview.started_at is None:
        interview.started_at = now
        interview.expires_at = now + timedelta(minutes=interview.duration_minutes)

    if target_state == InterviewState.COMPLETED:
        interview.completed_at = now

    _append_event(
        db,
        interview.id,
        event_type=event_type,
        actor="candidate",
        payload={"from": previous_state, "to": target_state.value},
    )
    db.commit()
    db.refresh(interview)
    return _serialize_interview(db, interview)
