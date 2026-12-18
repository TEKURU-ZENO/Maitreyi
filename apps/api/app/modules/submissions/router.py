from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.infrastructure.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.execution.schemas import ExecutionResultResponse
from app.modules.execution.service import serialize_execution_for_candidate
from app.modules.submissions.schemas import (
    SubmissionCreateRequest,
    SubmissionResponse,
    WorkspaceDraftResponse,
    WorkspaceDraftUpsertRequest,
)
from app.modules.submissions.service import (
    _serialize_submission,
    create_and_execute_submission,
    get_owned_submission,
    get_workspace_draft,
    list_candidate_submissions,
    upsert_workspace_draft,
)

router = APIRouter(prefix="/submissions", tags=["submissions"])


@router.put("/draft", response_model=WorkspaceDraftResponse)
def save_draft(
    payload: WorkspaceDraftUpsertRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkspaceDraftResponse:
    return upsert_workspace_draft(db, current_user, payload)


@router.get("/draft", response_model=WorkspaceDraftResponse | None)
def read_draft(
    question_id: str = Query(...),
    language: str = Query(default="python"),
    interview_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkspaceDraftResponse | None:
    return get_workspace_draft(
        db,
        current_user,
        question_identifier=question_id,
        language=language,
        interview_id=interview_id,
    )


@router.post("", response_model=SubmissionResponse, status_code=status.HTTP_201_CREATED)
def submit_code(
    payload: SubmissionCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SubmissionResponse:
    return create_and_execute_submission(db, current_user, payload)


@router.get("", response_model=list[SubmissionResponse])
def list_submissions(
    question_id: str | None = Query(default=None),
    interview_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SubmissionResponse]:
    return list_candidate_submissions(
        db,
        current_user,
        question_identifier=question_id,
        interview_id=interview_id,
    )


@router.get("/{submission_id}", response_model=SubmissionResponse)
def read_submission(
    submission_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SubmissionResponse:
    sub = get_owned_submission(db, current_user, submission_id)
    return _serialize_submission(sub)


@router.get("/{submission_id}/results", response_model=ExecutionResultResponse)
def read_submission_results(
    submission_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ExecutionResultResponse:
    sub = get_owned_submission(db, current_user, submission_id)
    if sub.execution_result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Execution results are not yet available for this submission.",
        )
    return serialize_execution_for_candidate(sub.execution_result)
