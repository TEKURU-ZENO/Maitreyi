from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.infrastructure.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.interviews.schemas import (
    InterviewConfigurationRequest,
    InterviewResponse,
)
from app.modules.interviews.service import (
    _serialize_interview,
    create_interview,
    get_owned_interview,
    list_candidate_interviews,
    transition_interview,
)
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
    interview = get_owned_interview(db, current_user, interview_id)
    return _serialize_interview(db, interview)


@router.post("/{interview_id}/start", response_model=InterviewResponse)
def start_interview(
    interview_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewResponse:
    return transition_interview(
        db,
        current_user,
        interview_id,
        InterviewState.CODING,
        "interview.started",
    )


@router.post("/{interview_id}/pause", response_model=InterviewResponse)
def pause_interview(
    interview_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewResponse:
    return transition_interview(
        db,
        current_user,
        interview_id,
        InterviewState.PAUSED,
        "interview.paused",
    )


@router.post("/{interview_id}/resume", response_model=InterviewResponse)
def resume_interview(
    interview_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewResponse:
    return transition_interview(
        db,
        current_user,
        interview_id,
        InterviewState.CODING,
        "interview.resumed",
    )


@router.post("/{interview_id}/complete", response_model=InterviewResponse)
def complete_interview(
    interview_id: str,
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
    )
