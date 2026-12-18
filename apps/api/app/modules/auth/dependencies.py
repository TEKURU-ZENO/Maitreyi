from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.infrastructure.database.session import get_db
from app.modules.auth.models import User
from app.modules.candidates.models import CandidatePreference, CandidateProfile

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token.",
        )

    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        ) from exc

    user_id = payload.get("sub")
    email = payload.get("email")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed token payload.",
        )

    user = db.scalar(select(User).where(User.id == str(user_id)))
    # Auto-provision external Supabase Auth JWT users on first authenticated API call
    if user is None and email:
        user = User(
            id=str(user_id),
            email=str(email).lower(),
            password_hash=None,
            auth_provider="supabase",
        )
        db.add(user)
        db.flush()
        db.add(
            CandidateProfile(
                user_id=user.id,
                full_name=str(email).split("@")[0],
                target_role="SDE",
                experience_level="Fresher",
                primary_language="python",
            )
        )
        db.add(CandidatePreference(user_id=user.id))
        db.commit()
        db.refresh(user)

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated candidate not found or inactive.",
        )

    return user
