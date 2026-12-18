from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.infrastructure.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.evaluation.schemas import (
    EvaluationOverrideRequest,
    EvaluationResponse,
)
from app.modules.evaluation.service import (
    evaluate_interview_session,
    get_interview_evaluation,
    override_evaluation_scores,
)

router = APIRouter(prefix="/evaluations", tags=["evaluations"])


@router.post("/{interview_id}/evaluate", response_model=EvaluationResponse)
def run_evaluation(
    interview_id: str,
    recompute: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EvaluationResponse:
    return evaluate_interview_session(db, current_user, interview_id, force_recompute=recompute)


@router.get("/{interview_id}", response_model=EvaluationResponse)
def read_evaluation(
    interview_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EvaluationResponse:
    return get_interview_evaluation(db, current_user, interview_id)


@router.post("/{interview_id}/override", response_model=EvaluationResponse)
def human_override_evaluation(
    interview_id: str,
    payload: EvaluationOverrideRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EvaluationResponse:
    return override_evaluation_scores(db, current_user, interview_id, payload)
