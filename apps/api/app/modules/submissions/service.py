import hashlib

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.rate_limit import rate_limiter
from app.modules.assistant.models import AssistantInteraction, CodeProvenanceRecord
from app.modules.auth.models import User
from app.modules.execution.service import (
    execute_submission_against_tests,
    serialize_execution_for_candidate,
)
from app.modules.interviews.models import InterviewQuestion
from app.modules.interviews.service import get_owned_interview
from app.modules.orchestration.event_store import append_interview_event
from app.modules.questions.models import Question, QuestionVersion
from app.modules.submissions.models import Submission, WorkspaceDraft
from app.modules.submissions.schemas import (
    SubmissionCreateRequest,
    SubmissionResponse,
    WorkspaceDraftResponse,
    WorkspaceDraftUpsertRequest,
)
from app.modules.transcripts.service import append_transcript_entry


def _resolve_question_and_version(
    db: Session,
    identifier: str,
) -> tuple[Question, QuestionVersion]:
    question = db.scalar(
        select(Question).where(
            (Question.id == identifier)
            | (Question.slug == identifier)
            | (Question.code == identifier),
            Question.is_active.is_(True),
        )
    )
    if question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Question '{identifier}' not found.",
        )
    qv = db.scalar(
        select(QuestionVersion).where(
            QuestionVersion.question_id == question.id,
            QuestionVersion.version == question.active_version,
        )
    )
    if qv is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Active question version missing.",
        )
    return question, qv


def upsert_workspace_draft(
    db: Session,
    user: User,
    payload: WorkspaceDraftUpsertRequest,
) -> WorkspaceDraftResponse:
    question, _ = _resolve_question_and_version(db, payload.question_id)
    scope = payload.interview_id or "practice"
    if payload.interview_id:
        get_owned_interview(db, user, payload.interview_id)

    draft = db.scalar(
        select(WorkspaceDraft).where(
            WorkspaceDraft.user_id == user.id,
            WorkspaceDraft.question_id == question.id,
            WorkspaceDraft.language == payload.language,
            WorkspaceDraft.interview_scope == scope,
        )
    )
    if draft is None:
        draft = WorkspaceDraft(
            user_id=user.id,
            question_id=question.id,
            interview_id=payload.interview_id,
            interview_scope=scope,
            language=payload.language,
            source_code=payload.source_code,
        )
        db.add(draft)
    else:
        draft.source_code = payload.source_code

    db.commit()
    db.refresh(draft)
    return WorkspaceDraftResponse(
        question_id=draft.question_id,
        interview_id=draft.interview_id,
        language=draft.language,
        source_code=draft.source_code,
        updated_at=draft.updated_at,
    )


def get_workspace_draft(
    db: Session,
    user: User,
    question_identifier: str,
    language: str,
    interview_id: str | None = None,
) -> WorkspaceDraftResponse | None:
    question, _ = _resolve_question_and_version(db, question_identifier)
    scope = interview_id or "practice"
    if interview_id:
        get_owned_interview(db, user, interview_id)

    draft = db.scalar(
        select(WorkspaceDraft).where(
            WorkspaceDraft.user_id == user.id,
            WorkspaceDraft.question_id == question.id,
            WorkspaceDraft.language == language,
            WorkspaceDraft.interview_scope == scope,
        )
    )
    if draft is None:
        return None
    return WorkspaceDraftResponse(
        question_id=draft.question_id,
        interview_id=draft.interview_id,
        language=draft.language,
        source_code=draft.source_code,
        updated_at=draft.updated_at,
    )


def _serialize_submission(sub: Submission) -> SubmissionResponse:
    exec_resp = (
        serialize_execution_for_candidate(sub.execution_result)
        if sub.execution_result is not None
        else None
    )
    return SubmissionResponse(
        id=sub.id,
        user_id=sub.user_id,
        interview_id=sub.interview_id,
        question_id=sub.question_id,
        question_version_id=sub.question_version_id,
        version_number=sub.version_number,
        mode=sub.mode,
        language=sub.language,
        source_code=sub.source_code,
        code_sha256=sub.code_sha256,
        status=sub.status,
        created_at=sub.created_at,
        execution_result=exec_resp,
    )


def create_and_execute_submission(
    db: Session,
    user: User,
    payload: SubmissionCreateRequest,
) -> SubmissionResponse:
    rate_limiter.check_rate_limit("code_submission", user.id, max_requests=40, window_seconds=60.0)
    if not payload.source_code.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Submitted source code cannot be empty.",
        )

    question, qv = _resolve_question_and_version(db, payload.question_id)
    if payload.language not in qv.supported_languages:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Language '{payload.language}' is not supported for {question.code}.",
        )

    if payload.interview_id:
        interview = get_owned_interview(db, user, payload.interview_id)
        if interview.status in {"COMPLETED", "CANCELLED", "EXPIRED"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot submit code to an interview in {interview.status} state.",
            )

    version_query = select(func.max(Submission.version_number)).where(
        Submission.user_id == user.id,
        Submission.question_id == question.id,
    )
    if payload.interview_id:
        version_query = version_query.where(Submission.interview_id == payload.interview_id)
    else:
        version_query = version_query.where(Submission.interview_id.is_(None))

    next_version = int(db.scalar(version_query) or 0) + 1
    code_hash = hashlib.sha256(payload.source_code.encode("utf-8")).hexdigest()

    submission = Submission(
        user_id=user.id,
        interview_id=payload.interview_id,
        question_id=question.id,
        question_version_id=qv.id,
        version_number=next_version,
        mode=payload.mode,
        language=payload.language,
        source_code=payload.source_code,
        code_sha256=code_hash,
        status="RUNNING",
    )
    db.add(submission)
    db.flush()

    # Keep auto-save draft in sync with latest submitted code
    upsert_workspace_draft(
        db,
        user,
        WorkspaceDraftUpsertRequest(
            question_id=question.id,
            interview_id=payload.interview_id,
            language=payload.language,
            source_code=payload.source_code,
        ),
    )

    exec_result = execute_submission_against_tests(db, submission, qv)

    # Record independent vs AI-assisted code provenance (Phase 9.4)
    accepted_agent = db.scalar(
        select(AssistantInteraction)
        .where(
            AssistantInteraction.user_id == user.id,
            AssistantInteraction.question_id == question.id,
            AssistantInteraction.mode == "AGENT",
            AssistantInteraction.decision == "ACCEPTED",
        )
        .order_by(AssistantInteraction.created_at.desc())
        .limit(1)
    )
    if accepted_agent and accepted_agent.proposed_code:
        prop_len = max(len(accepted_agent.proposed_code.strip()), 1)
        sub_len = max(len(payload.source_code.strip()), 1)
        assisted_ratio = round(min(1.0, prop_len / sub_len), 3) if accepted_agent.proposed_code.strip() in payload.source_code else 0.35
        source_type = "AI_AGENT_ACCEPTED" if accepted_agent.proposed_code.strip() == payload.source_code.strip() else "AI_MODIFIED"
        db.add(
            CodeProvenanceRecord(
                user_id=user.id,
                interview_id=payload.interview_id,
                question_id=question.id,
                submission_id=submission.id,
                interaction_id=accepted_agent.id,
                source_type=source_type,
                code_sha256=code_hash,
                assisted_char_ratio=assisted_ratio,
            )
        )
    else:
        db.add(
            CodeProvenanceRecord(
                user_id=user.id,
                interview_id=payload.interview_id,
                question_id=question.id,
                submission_id=submission.id,
                interaction_id=None,
                source_type="INDEPENDENT",
                code_sha256=code_hash,
                assisted_char_ratio=0.0,
            )
        )

    if payload.interview_id:
        iq = db.scalar(
            select(InterviewQuestion).where(
                InterviewQuestion.interview_id == payload.interview_id,
                InterviewQuestion.question_id == question.id,
            )
        )
        if iq is not None:
            iq.attempts_count += 1

        ev = append_interview_event(
            db,
            payload.interview_id,
            event_type="submission.executed",
            actor="candidate",
            payload={
                "submission_id": submission.id,
                "execution_result_id": exec_result.id,
                "question_id": question.id,
                "version_number": submission.version_number,
                "mode": submission.mode,
                "verdict": exec_result.verdict,
                "passed_count": exec_result.passed_count,
                "total_count": exec_result.total_count,
            },
        )
        append_transcript_entry(
            db,
            interview_id=payload.interview_id,
            speaker="system",
            question_id=question.id,
            submission_id=submission.id,
            execution_result_id=exec_result.id,
            event_id=ev.id,
            content=(
                f"Code submission v{submission.version_number} ({submission.mode.upper()}, {submission.language}) "
                f"-> {exec_result.verdict} ({exec_result.passed_count}/{exec_result.total_count} tests passed "
                f"in {exec_result.runtime_ms} ms)."
            ),
        )

    db.commit()
    db.refresh(submission)
    return _serialize_submission(submission)


def get_owned_submission(db: Session, user: User, submission_id: str) -> Submission:
    sub = db.scalar(select(Submission).where(Submission.id == submission_id))
    if sub is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found.",
        )
    if sub.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this submission.",
        )
    return sub


def list_candidate_submissions(
    db: Session,
    user: User,
    question_identifier: str | None = None,
    interview_id: str | None = None,
) -> list[SubmissionResponse]:
    stmt = select(Submission).where(Submission.user_id == user.id)
    if question_identifier:
        question, _ = _resolve_question_and_version(db, question_identifier)
        stmt = stmt.where(Submission.question_id == question.id)
    if interview_id:
        get_owned_interview(db, user, interview_id)
        stmt = stmt.where(Submission.interview_id == interview_id)

    stmt = stmt.order_by(Submission.created_at.desc(), Submission.version_number.desc()).limit(50)
    rows = list(db.scalars(stmt).all())
    return [_serialize_submission(row) for row in rows]
