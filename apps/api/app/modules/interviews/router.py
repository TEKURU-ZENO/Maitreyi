from typing import Any

from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.orm import Session

from app.infrastructure.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.interviews.replay import build_interview_replay
from app.modules.interviews.schemas import (
    InterviewConfigurationRequest,
    InterviewEventResponse,
    InterviewResponse,
    MediaConsentResponse,
    MediaConsentUpdateRequest,
    SessionRecoveryResponse,
)
from app.modules.interviews.service import (
    _serialize_interview,
    advance_or_skip_question,
    create_interview,
    get_interview_event_log,
    get_owned_interview,
    list_candidate_interviews,
    recover_interview_session,
    transition_interview,
    upsert_media_consent,
)
from app.modules.orchestration.event_store import verify_interview_event_chain
from app.modules.orchestration.state_machine import InterviewState

router = APIRouter(prefix="/interviews", tags=["interviews"])


@router.post("", response_model=InterviewResponse, status_code=status.HTTP_201_CREATED)
def initialize_interview(
    payload: InterviewConfigurationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewResponse:
    return create_interview(db, current_user, payload)


@router.get("", response_model=list[InterviewResponse])
def list_my_interviews(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[InterviewResponse]:
    return list_candidate_interviews(db, current_user)


@router.get("/{interview_id}", response_model=InterviewResponse)
def read_interview(
    interview_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewResponse:
    interview = get_owned_interview(db, current_user, interview_id, allow_recruiter=True)
    return _serialize_interview(db, interview)


@router.get("/{interview_id}/recover", response_model=SessionRecoveryResponse)
def recover_session(
    interview_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SessionRecoveryResponse:
    return recover_interview_session(db, current_user, interview_id)


@router.get("/{interview_id}/events", response_model=list[InterviewEventResponse])
def read_interview_events(
    interview_id: str,
    after_sequence: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[InterviewEventResponse]:
    return get_interview_event_log(db, current_user, interview_id, after_sequence=after_sequence)


@router.get("/{interview_id}/verify-integrity")
def check_event_chain_integrity(
    interview_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    interview = get_owned_interview(db, current_user, interview_id, allow_recruiter=True)
    return verify_interview_event_chain(db, interview.id)


@router.get("/{interview_id}/replay")
def read_interview_replay(
    interview_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return build_interview_replay(db, current_user, interview_id)


@router.post("/{interview_id}/start", response_model=InterviewResponse)
def start_interview(
    interview_id: str,
    x_idempotency_key: str | None = Header(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewResponse:
    return transition_interview(
        db,
        current_user,
        interview_id,
        InterviewState.CODING,
        "interview.started",
        idempotency_key=x_idempotency_key,
    )


@router.post("/{interview_id}/enter-discussion", response_model=InterviewResponse)
def enter_discussion(
    interview_id: str,
    x_idempotency_key: str | None = Header(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewResponse:
    return transition_interview(
        db,
        current_user,
        interview_id,
        InterviewState.DISCUSSION,
        "interview.discussion_started",
        idempotency_key=x_idempotency_key,
    )


@router.post("/{interview_id}/return-to-coding", response_model=InterviewResponse)
def return_to_coding(
    interview_id: str,
    x_idempotency_key: str | None = Header(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewResponse:
    return transition_interview(
        db,
        current_user,
        interview_id,
        InterviewState.CODING,
        "interview.coding_resumed",
        idempotency_key=x_idempotency_key,
    )


@router.post("/{interview_id}/next-question", response_model=InterviewResponse)
def next_question(
    interview_id: str,
    x_idempotency_key: str | None = Header(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewResponse:
    return advance_or_skip_question(
        db,
        current_user,
        interview_id,
        skip=False,
        idempotency_key=x_idempotency_key,
    )


@router.post("/{interview_id}/skip-question", response_model=InterviewResponse)
def skip_question(
    interview_id: str,
    x_idempotency_key: str | None = Header(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewResponse:
    return advance_or_skip_question(
        db,
        current_user,
        interview_id,
        skip=True,
        idempotency_key=x_idempotency_key,
    )


@router.post("/{interview_id}/pause", response_model=InterviewResponse)
def pause_interview(
    interview_id: str,
    x_idempotency_key: str | None = Header(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewResponse:
    return transition_interview(
        db,
        current_user,
        interview_id,
        InterviewState.PAUSED,
        "interview.paused",
        idempotency_key=x_idempotency_key,
    )


@router.post("/{interview_id}/resume", response_model=InterviewResponse)
def resume_interview(
    interview_id: str,
    x_idempotency_key: str | None = Header(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewResponse:
    return transition_interview(
        db,
        current_user,
        interview_id,
        InterviewState.CODING,
        "interview.resumed",
        idempotency_key=x_idempotency_key,
    )


@router.post("/{interview_id}/cancel", response_model=InterviewResponse)
def cancel_interview(
    interview_id: str,
    x_idempotency_key: str | None = Header(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewResponse:
    return transition_interview(
        db,
        current_user,
        interview_id,
        InterviewState.CANCELLED,
        "interview.cancelled",
        idempotency_key=x_idempotency_key,
    )


@router.post("/{interview_id}/complete", response_model=InterviewResponse)
def complete_interview(
    interview_id: str,
    x_idempotency_key: str | None = Header(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewResponse:
    interview = get_owned_interview(db, current_user, interview_id)
    if interview.status not in {InterviewState.EVALUATING.value, InterviewState.COMPLETED.value}:
        transition_interview(
            db,
            current_user,
            interview_id,
            InterviewState.EVALUATING,
            "interview.evaluating",
        )
    return transition_interview(
        db,
        current_user,
        interview_id,
        InterviewState.COMPLETED,
        "interview.completed",
        idempotency_key=x_idempotency_key,
    )


@router.put("/{interview_id}/media-consent", response_model=MediaConsentResponse)
def update_media_consent(
    interview_id: str,
    payload: MediaConsentUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MediaConsentResponse:
    return upsert_media_consent(db, current_user, interview_id, payload)
