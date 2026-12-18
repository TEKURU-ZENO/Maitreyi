from typing import Any

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.infrastructure.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.candidates.intelligence import (
    build_candidate_analytics_and_intelligence,
    delete_candidate_account,
    export_candidate_data_bundle,
)
from app.modules.candidates.schemas import (
    CandidateProfileResponse,
    CandidateProfileUpdateRequest,
)
from app.modules.candidates.service import (
    get_candidate_profile,
    update_candidate_profile,
)

router = APIRouter(prefix="/candidates", tags=["candidates"])


@router.get("/me", response_model=CandidateProfileResponse)
def read_my_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CandidateProfileResponse:
    return get_candidate_profile(db, current_user)


@router.patch("/me", response_model=CandidateProfileResponse)
def patch_my_profile(
    payload: CandidateProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CandidateProfileResponse:
    return update_candidate_profile(db, current_user, payload)


@router.get("/me/analytics")
@router.get("/me/intelligence")
def read_my_intelligence(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return build_candidate_analytics_and_intelligence(db, current_user)


@router.get("/me/export")
def export_my_data(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return export_candidate_data_bundle(db, current_user)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_account(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    delete_candidate_account(db, current_user)
