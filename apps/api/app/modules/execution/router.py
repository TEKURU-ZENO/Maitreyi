from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.infrastructure.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.execution.schemas import (
    ExecutionHealthResponse,
    ExecutionResultResponse,
)
from app.modules.execution.service import (
    get_execution_health,
    get_owned_execution_result,
)

router = APIRouter(prefix="/executions", tags=["executions"])


@router.get("/health", response_model=ExecutionHealthResponse)
def execution_health() -> ExecutionHealthResponse:
    return get_execution_health()


@router.get("/{execution_id}", response_model=ExecutionResultResponse)
def read_execution(
    execution_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ExecutionResultResponse:
    return get_owned_execution_result(db, current_user, execution_id)
