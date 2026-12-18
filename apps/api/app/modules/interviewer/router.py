from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.infrastructure.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.interviewer.decision_engine import (
    InterviewerDecisionOutput,
    InterviewerRespondRequest,
    handle_candidate_response,
    introduce_active_question,
    probe_latest_submission,
)

router = APIRouter(prefix="/interviewer", tags=["interviewer"])


@router.post("/{interview_id}/introduce", response_model=InterviewerDecisionOutput)
def introduce_question(
    interview_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewerDecisionOutput:
    return introduce_active_question(db, current_user, interview_id)


@router.post("/{interview_id}/respond", response_model=InterviewerDecisionOutput)
def respond_to_interviewer(
    interview_id: str,
    payload: InterviewerRespondRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewerDecisionOutput:
    return handle_candidate_response(db, current_user, interview_id, payload.message)


@router.post("/{interview_id}/probe-submission", response_model=InterviewerDecisionOutput)
def trigger_submission_probe(
    interview_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewerDecisionOutput:
    return probe_latest_submission(db, current_user, interview_id)
