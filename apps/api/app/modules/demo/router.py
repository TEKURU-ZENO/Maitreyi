import hmac
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.rate_limit import rate_limiter
from app.core.security import decode_access_token
from app.infrastructure.database.session import get_db
from app.modules.auth.dependencies import bearer_scheme
from app.modules.demo.service import DEMO_EMAIL, bootstrap_founder_demo

router = APIRouter(prefix="/demo", tags=["founder-demo"])


def _assert_demo_enabled() -> None:
    settings = get_settings()
    if not settings.is_founder_demo_allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Founder Demo sandbox endpoints are disabled in this deployment environment.",
        )


def _client_ip(request: Request) -> str:
    return (request.client.host if request.client else "unknown") or "unknown"


@router.post("/bootstrap", status_code=status.HTTP_201_CREATED)
def launch_founder_demo(
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _assert_demo_enabled()
    rate_limiter.check_rate_limit("demo_bootstrap", _client_ip(request), max_requests=12, window_seconds=60.0)
    return bootstrap_founder_demo(db, force_reset=False)


@router.post("/reset", status_code=status.HTTP_201_CREATED)
def reset_founder_demo(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _assert_demo_enabled()
    settings = get_settings()
    rate_limiter.check_rate_limit("demo_reset", _client_ip(request), max_requests=4, window_seconds=60.0)

    authorized = False
    demo_key = request.headers.get("X-Founder-Demo-Key", "")
    if settings.founder_demo_reset_secret and demo_key:
        if hmac.compare_digest(demo_key, settings.founder_demo_reset_secret):
            authorized = True

    if not authorized and credentials and credentials.scheme.lower() == "bearer":
        try:
            payload = decode_access_token(credentials.credentials)
            if str(payload.get("email", "")).lower() == DEMO_EMAIL and payload.get("scope") == "demo_sandbox":
                authorized = True
        except Exception:
            authorized = False

    if not authorized:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Demo reset requires an active demo_sandbox Bearer token or valid X-Founder-Demo-Key.",
        )
    return bootstrap_founder_demo(db, force_reset=True)
