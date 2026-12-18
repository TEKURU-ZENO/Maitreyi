from typing import Any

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
from app.modules.questions.verifier import (
    get_question_bank_coverage,
    verify_question_bank,
)

router = APIRouter(prefix="/questions", tags=["questions"])


@router.get("", response_model=list[QuestionSummaryResponse])
def list_questions(
    difficulty: str | None = Query(default=None),
    topic: str | None = Query(default=None),
    interview_type: str | None = Query(default=None),
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[QuestionSummaryResponse]:
    return list_verified_questions(
        db,
        difficulty=difficulty,
        topic=topic,
        interview_type=interview_type,
    )


@router.get("/coverage")
def question_coverage(
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return get_question_bank_coverage(db)


@router.post("/verify-bank")
def run_bank_verification(
    execute_reference: bool = Query(default=True),
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return verify_question_bank(db, execute_reference_solutions=execute_reference)


@router.get("/{identifier}", response_model=QuestionDetailResponse)
def read_question(
    identifier: str,
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> QuestionDetailResponse:
    return get_question_detail(db, identifier)
