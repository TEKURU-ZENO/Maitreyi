from collections.abc import Callable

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


DEMO_SANDBOX_EMAIL = "founder.demo@maitreyi.ai"


def is_demo_sandbox_user(user: User) -> bool:
    scope = getattr(user, "_token_scope", "standard")
    return scope == "demo_sandbox" or user.email.lower() == DEMO_SANDBOX_EMAIL


def assert_not_demo_sandbox(user: User, action_label: str = "access multi-tenant organization resources") -> None:
    if is_demo_sandbox_user(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Demo sandbox credentials cannot {action_label}. Sign in with a standard account.",
        )


def authenticate_token_string(token: str, db: Session) -> User:
    try:
        payload = decode_access_token(token)
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        ) from exc

    user_id = payload.get("sub")
    email = payload.get("email")
    token_scope = str(payload.get("scope", "standard"))
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed token payload.",
        )

    user = db.scalar(select(User).where(User.id == str(user_id)))
    if user is None and email:
        if str(email).lower() == DEMO_SANDBOX_EMAIL or token_scope == "demo_sandbox":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Demo session expired or reset. Re-launch demo bootstrap.",
            )
        user = User(
            id=str(user_id),
            email=str(email).lower(),
            password_hash=None,
            auth_provider="supabase",
            role="candidate",
            email_verified=True,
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
            detail="Authenticated user not found or inactive.",
        )
    user._token_scope = token_scope  # type: ignore[attr-defined]
    return user


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token.",
        )
    return authenticate_token_string(credentials.credentials, db)


def require_roles(*allowed_roles: str) -> Callable[[User], User]:
    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of roles: {', '.join(allowed_roles)}.",
            )
        return current_user

    return _checker
