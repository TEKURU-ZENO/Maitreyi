from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.infrastructure.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.questions.schemas import (
    QuestionDetailResponse,
    QuestionSummaryResponse,
)
from app.modules.questions.service import (
    get_question_detail,
    list_verified_questions,
)

router = APIRouter(prefix="/questions", tags=["questions"])


@router.get("", response_model=list[QuestionSummaryResponse])
def list_questions(
    difficulty: str | None = Query(default=None),
    topic: str | None = Query(default=None),
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[QuestionSummaryResponse]:
    return list_verified_questions(db, difficulty=difficulty, topic=topic)


@router.get("/{identifier}", response_model=QuestionDetailResponse)
def read_question(
    identifier: str,
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> QuestionDetailResponse:
    return get_question_detail(db, identifier)
