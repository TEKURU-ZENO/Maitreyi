from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.modules.auth.models import User
from app.modules.auth.schemas import (
    AuthTokenResponse,
    LoginRequest,
    RegisterRequest,
    UserSummary,
)
from app.modules.candidates.models import CandidatePreference, CandidateProfile


def build_user_summary(user: User) -> UserSummary:
    profile = user.profile
    return UserSummary(
        id=user.id,
        email=user.email,
        full_name=profile.full_name if profile else user.email.split("@")[0],
        target_role=profile.target_role if profile else "SDE",
        experience_level=profile.experience_level if profile else "Fresher",
        primary_language=profile.primary_language if profile else "python",
        created_at=user.created_at,
    )


def register_candidate(db: Session, payload: RegisterRequest) -> AuthTokenResponse:
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        auth_provider="local_jwt",
    )
    db.add(user)
    db.flush()

    profile = CandidateProfile(
        user_id=user.id,
        full_name=payload.full_name.strip(),
        target_role=payload.target_role,
        experience_level=payload.experience_level,
        primary_language=payload.primary_language,
    )
    preferences = CandidatePreference(
        user_id=user.id,
        preferred_difficulty="Easy" if payload.experience_level == "Fresher" else "Medium",
        preferred_duration_minutes=30,
        preferred_languages=[payload.primary_language],
    )
    db.add_all([profile, preferences])
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=user.id, email=user.email)
    return AuthTokenResponse(access_token=token, user=build_user_summary(user))


def login_candidate(db: Session, payload: LoginRequest) -> AuthTokenResponse:
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not user.password_hash or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Candidate account is inactive.",
        )

    token = create_access_token(subject=user.id, email=user.email)
    return AuthTokenResponse(access_token=token, user=build_user_summary(user))
