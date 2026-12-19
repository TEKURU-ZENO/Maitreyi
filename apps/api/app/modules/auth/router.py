from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.infrastructure.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.auth.schemas import (
    ActionTokenDispatchResponse,
    AuthTokenResponse,
    EmailVerifyConfirmPayload,
    LoginRequest,
    PasswordResetConfirmPayload,
    PasswordResetRequestPayload,
    RefreshTokenRequest,
    RegisterRequest,
    SessionInfoResponse,
    UserSummary,
    WebSocketTicketRequest,
    WebSocketTicketResponse,
)
from app.modules.auth.service import (
    build_user_summary,
    confirm_email_verification,
    confirm_password_reset,
    issue_websocket_ticket,
    list_user_sessions,
    login_candidate,
    register_candidate,
    request_email_verification,
    request_password_reset,
    revoke_session_token,
    rotate_refresh_token,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_meta(request: Request) -> tuple[str | None, str | None]:
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")
    return ip, ua


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    ip, ua = _client_meta(request)
    return register_candidate(db, payload, ip_address=ip, user_agent=ua)


@router.post("/login", response_model=AuthTokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    ip, ua = _client_meta(request)
    return login_candidate(db, payload, ip_address=ip, user_agent=ua)


@router.post("/refresh", response_model=AuthTokenResponse)
def refresh_tokens(
    payload: RefreshTokenRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    ip, ua = _client_meta(request)
    return rotate_refresh_token(db, payload, ip_address=ip, user_agent=ua)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    payload: RefreshTokenRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    revoke_session_token(
        db,
        current_user,
        refresh_token=payload.refresh_token if payload else None,
    )


@router.get("/sessions", response_model=list[SessionInfoResponse])
def get_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SessionInfoResponse]:
    return list_user_sessions(db, current_user)


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    revoke_session_token(db, current_user, session_id=session_id)


@router.post("/verify-email/request", response_model=ActionTokenDispatchResponse)
def send_email_verification(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ActionTokenDispatchResponse:
    return request_email_verification(db, current_user)


@router.post("/verify-email/confirm", response_model=UserSummary)
def verify_email(
    payload: EmailVerifyConfirmPayload,
    db: Session = Depends(get_db),
) -> UserSummary:
    return confirm_email_verification(db, payload.token)


@router.post("/password-reset/request", response_model=ActionTokenDispatchResponse)
def send_password_reset(
    payload: PasswordResetRequestPayload,
    db: Session = Depends(get_db),
) -> ActionTokenDispatchResponse:
    return request_password_reset(db, payload)


@router.post("/password-reset/confirm", response_model=ActionTokenDispatchResponse)
def reset_password(
    payload: PasswordResetConfirmPayload,
    db: Session = Depends(get_db),
) -> ActionTokenDispatchResponse:
    return confirm_password_reset(db, payload)


@router.get("/me", response_model=UserSummary)
def me(current_user: User = Depends(get_current_user)) -> UserSummary:
    return build_user_summary(current_user)


@router.post("/ws-ticket", response_model=WebSocketTicketResponse, status_code=status.HTTP_201_CREATED)
def create_ws_ticket(
    payload: WebSocketTicketRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WebSocketTicketResponse:
    return issue_websocket_ticket(db, current_user, payload.interview_id)
