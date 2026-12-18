from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.infrastructure.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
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
