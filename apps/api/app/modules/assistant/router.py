from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.infrastructure.database.session import get_db
from app.modules.assistant.service import (
    AssistantDecisionRequest,
    AssistantInteractionResponse,
    AssistantQueryRequest,
    decide_agent_suggestion,
    handle_assistant_interaction,
    list_assistant_history,
)
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/interact", response_model=AssistantInteractionResponse, status_code=status.HTTP_201_CREATED)
def interact_with_assistant(
    payload: AssistantQueryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AssistantInteractionResponse:
    return handle_assistant_interaction(db, current_user, payload)


@router.post("/suggestions/{interaction_id}/decide", response_model=AssistantInteractionResponse)
def decide_suggestion(
    interaction_id: str,
    payload: AssistantDecisionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AssistantInteractionResponse:
    return decide_agent_suggestion(db, current_user, interaction_id, payload)


@router.get("/history", response_model=list[AssistantInteractionResponse])
def read_assistant_history(
    question_id: str | None = Query(default=None),
    interview_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AssistantInteractionResponse]:
    return list_assistant_history(db, current_user, question_id=question_id, interview_id=interview_id)
