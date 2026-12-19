from datetime import timedelta, timezone
import hashlib
import secrets

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.rate_limit import rate_limiter
from app.core.security import create_access_token, hash_password, verify_password
from app.infrastructure.database.base import new_uuid_str, utc_now
from app.modules.auth.models import (
    AuditLog,
    AuthActionToken,
    RefreshTokenSession,
    User,
)
from app.modules.auth.schemas import (
    ActionTokenDispatchResponse,
    AuthTokenResponse,
    LoginRequest,
    PasswordResetConfirmPayload,
    PasswordResetRequestPayload,
    RefreshTokenRequest,
    RegisterRequest,
    SessionInfoResponse,
    UserSummary,
    WebSocketTicketResponse,
)
from app.modules.candidates.models import CandidatePreference, CandidateProfile


def _sha256(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _as_utc(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def record_audit_log(
    db: Session,
    action: str,
    resource_type: str,
    actor_user_id: str | None = None,
    resource_id: str | None = None,
    organization_id: str | None = None,
    ip_address: str | None = None,
    metadata: dict | None = None,
) -> None:
    db.add(
        AuditLog(
            actor_user_id=actor_user_id,
            organization_id=organization_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            ip_address=ip_address,
            metadata_json=metadata or {},
        )
    )


def build_user_summary(user: User) -> UserSummary:
    profile = user.profile
    return UserSummary(
        id=user.id,
        email=user.email,
        full_name=profile.full_name if profile else user.email.split("@")[0],
        role=user.role,
        email_verified=user.email_verified,
        target_role=profile.target_role if profile else "SDE",
        experience_level=profile.experience_level if profile else "Fresher",
        primary_language=profile.primary_language if profile else "python",
        created_at=user.created_at,
    )


def _issue_refresh_token(
    db: Session,
    user_id: str,
    family_id: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[str, RefreshTokenSession]:
    settings = get_settings()
    raw_token = secrets.token_urlsafe(48)
    session_row = RefreshTokenSession(
        user_id=user_id,
        token_hash=_sha256(raw_token),
        family_id=family_id or new_uuid_str(),
        ip_address=ip_address,
        user_agent=(user_agent or "")[:250] or None,
        expires_at=utc_now() + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(session_row)
    db.flush()
    return raw_token, session_row


def _issue_action_token(db: Session, user_id: str, purpose: str, ttl_minutes: int = 60) -> str:
    raw = secrets.token_urlsafe(36)
    db.add(
        AuthActionToken(
            user_id=user_id,
            purpose=purpose,
            token_hash=_sha256(raw),
            expires_at=utc_now() + timedelta(minutes=ttl_minutes),
        )
    )
    db.flush()
    return raw


def register_candidate(
    db: Session,
    payload: RegisterRequest,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> AuthTokenResponse:
    rate_limiter.check_rate_limit("auth_register", ip_address or payload.email, max_requests=25, window_seconds=60.0)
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
        role=payload.account_role,
        email_verified=False,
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

    raw_refresh, _ = _issue_refresh_token(db, user.id, ip_address=ip_address, user_agent=user_agent)
    verify_token = _issue_action_token(db, user.id, purpose="email_verify", ttl_minutes=1440)
    record_audit_log(
        db,
        action="auth.register",
        resource_type="user",
        actor_user_id=user.id,
        resource_id=user.id,
        ip_address=ip_address,
        metadata={"role": user.role},
    )
    db.commit()
    db.refresh(user)

    settings = get_settings()
    token = create_access_token(subject=user.id, email=user.email)
    return AuthTokenResponse(
        access_token=token,
        refresh_token=raw_refresh,
        verification_token_preview=verify_token if settings.environment != "production" else None,
        user=build_user_summary(user),
    )


def login_candidate(
    db: Session,
    payload: LoginRequest,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> AuthTokenResponse:
    lock_key = payload.email
    rate_limiter.check_rate_limit("auth_login", ip_address or lock_key, max_requests=30, window_seconds=60.0)
    rate_limiter.assert_not_locked_out(lock_key)

    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not user.password_hash or not verify_password(payload.password, user.password_hash):
        rate_limiter.record_failed_login(lock_key)
        record_audit_log(
            db,
            action="auth.login_failed",
            resource_type="user",
            ip_address=ip_address,
            metadata={"email": payload.email},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Candidate account is inactive.",
        )

    rate_limiter.clear_failed_logins(lock_key)
    raw_refresh, _ = _issue_refresh_token(db, user.id, ip_address=ip_address, user_agent=user_agent)
    record_audit_log(
        db,
        action="auth.login",
        resource_type="user",
        actor_user_id=user.id,
        resource_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=user.id, email=user.email)
    return AuthTokenResponse(
        access_token=token,
        refresh_token=raw_refresh,
        user=build_user_summary(user),
    )


def rotate_refresh_token(
    db: Session,
    payload: RefreshTokenRequest,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> AuthTokenResponse:
    hashed = _sha256(payload.refresh_token)
    session_row = db.scalar(select(RefreshTokenSession).where(RefreshTokenSession.token_hash == hashed))
    now = utc_now()
    if session_row is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token.")

    # Reuse detection: if an already-revoked token is replayed, revoke entire token family!
    if session_row.revoked_at is not None:
        family_rows = list(
            db.scalars(
                select(RefreshTokenSession).where(
                    RefreshTokenSession.family_id == session_row.family_id,
                    RefreshTokenSession.revoked_at.is_(None),
                )
            ).all()
        )
        for row in family_rows:
            row.revoked_at = now
        record_audit_log(
            db,
            action="auth.refresh_token_reuse_detected",
            resource_type="auth_session",
            actor_user_id=session_row.user_id,
            resource_id=session_row.family_id,
            ip_address=ip_address,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token already used or revoked; session family invalidated.",
        )

    if _as_utc(session_row.expires_at) < now:
        session_row.revoked_at = now
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token expired.")

    user = db.scalar(select(User).where(User.id == session_row.user_id))
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive.")

    new_raw, new_session = _issue_refresh_token(
        db,
        user.id,
        family_id=session_row.family_id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    session_row.revoked_at = now
    session_row.replaced_by_id = new_session.id
    db.commit()
    db.refresh(user)

    access = create_access_token(subject=user.id, email=user.email)
    return AuthTokenResponse(
        access_token=access,
        refresh_token=new_raw,
        user=build_user_summary(user),
    )


def revoke_session_token(db: Session, user: User, refresh_token: str | None = None, session_id: str | None = None) -> None:
    now = utc_now()
    if refresh_token:
        row = db.scalar(
            select(RefreshTokenSession).where(
                RefreshTokenSession.user_id == user.id,
                RefreshTokenSession.token_hash == _sha256(refresh_token),
            )
        )
        if row and row.revoked_at is None:
            row.revoked_at = now
    elif session_id:
        row = db.scalar(
            select(RefreshTokenSession).where(
                RefreshTokenSession.id == session_id,
                RefreshTokenSession.user_id == user.id,
            )
        )
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
        row.revoked_at = now
    else:
        for row in db.scalars(
            select(RefreshTokenSession).where(
                RefreshTokenSession.user_id == user.id,
                RefreshTokenSession.revoked_at.is_(None),
            )
        ).all():
            row.revoked_at = now
    record_audit_log(
        db,
        action="auth.session_revoked",
        resource_type="auth_session",
        actor_user_id=user.id,
        resource_id=session_id or "current",
    )
    db.commit()


def list_user_sessions(db: Session, user: User) -> list[SessionInfoResponse]:
    rows = list(
        db.scalars(
            select(RefreshTokenSession)
            .where(RefreshTokenSession.user_id == user.id)
            .order_by(RefreshTokenSession.created_at.desc())
            .limit(20)
        ).all()
    )
    return [
        SessionInfoResponse(
            id=r.id,
            family_id=r.family_id,
            user_agent=r.user_agent,
            ip_address=r.ip_address,
            expires_at=r.expires_at,
            revoked_at=r.revoked_at,
            created_at=r.created_at,
        )
        for r in rows
    ]


def request_email_verification(db: Session, user: User) -> ActionTokenDispatchResponse:
    settings = get_settings()
    if user.email_verified:
        return ActionTokenDispatchResponse(status="already_verified", message="Email is already verified.")
    raw = _issue_action_token(db, user.id, purpose="email_verify", ttl_minutes=1440)
    db.commit()
    return ActionTokenDispatchResponse(
        status="dispatched",
        message="Email verification token generated.",
        dev_token=raw if settings.environment != "production" else None,
    )


def confirm_email_verification(db: Session, token: str) -> UserSummary:
    row = db.scalar(
        select(AuthActionToken).where(
            AuthActionToken.token_hash == _sha256(token),
            AuthActionToken.purpose == "email_verify",
        )
    )
    now = utc_now()
    if row is None or row.consumed_at is not None or _as_utc(row.expires_at) < now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification token.")
    user = db.scalar(select(User).where(User.id == row.user_id))
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    row.consumed_at = now
    user.email_verified = True
    record_audit_log(db, action="auth.email_verified", resource_type="user", actor_user_id=user.id, resource_id=user.id)
    db.commit()
    db.refresh(user)
    return build_user_summary(user)


def request_password_reset(db: Session, payload: PasswordResetRequestPayload) -> ActionTokenDispatchResponse:
    settings = get_settings()
    rate_limiter.check_rate_limit("password_reset", payload.email, max_requests=5, window_seconds=300.0)
    user = db.scalar(select(User).where(User.email == payload.email))
    dev_token: str | None = None
    if user is not None and user.is_active:
        raw = _issue_action_token(db, user.id, purpose="password_reset", ttl_minutes=30)
        record_audit_log(db, action="auth.password_reset_requested", resource_type="user", actor_user_id=user.id, resource_id=user.id)
        db.commit()
        if settings.environment != "production":
            dev_token = raw
    return ActionTokenDispatchResponse(
        status="dispatched",
        message="If an account matches that email, a password reset link has been issued.",
        dev_token=dev_token,
    )


def confirm_password_reset(db: Session, payload: PasswordResetConfirmPayload) -> ActionTokenDispatchResponse:
    row = db.scalar(
        select(AuthActionToken).where(
            AuthActionToken.token_hash == _sha256(payload.token),
            AuthActionToken.purpose == "password_reset",
        )
    )
    now = utc_now()
    if row is None or row.consumed_at is not None or _as_utc(row.expires_at) < now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired password reset token.")
    user = db.scalar(select(User).where(User.id == row.user_id))
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    row.consumed_at = now
    user.password_hash = hash_password(payload.new_password)
    # Revoke all existing refresh sessions on password change
    for sess in db.scalars(
        select(RefreshTokenSession).where(
            RefreshTokenSession.user_id == user.id,
            RefreshTokenSession.revoked_at.is_(None),
        )
    ).all():
        sess.revoked_at = now
    rate_limiter.clear_failed_logins(user.email)
    record_audit_log(db, action="auth.password_reset_completed", resource_type="user", actor_user_id=user.id, resource_id=user.id)
    db.commit()
    return ActionTokenDispatchResponse(status="completed", message="Password updated and prior sessions revoked.")


def issue_websocket_ticket(db: Session, user: User, interview_id: str) -> WebSocketTicketResponse:
    """Issues a short-lived (60s), single-use, interview-scoped opaque ticket so JWTs never appear in WS URLs."""
    settings = get_settings()
    ttl_sec = max(15, settings.ws_ticket_expire_seconds)
    raw = secrets.token_urlsafe(32)
    db.add(
        AuthActionToken(
            user_id=user.id,
            purpose=f"ws_ticket:{interview_id}",
            token_hash=_sha256(raw),
            expires_at=utc_now() + timedelta(seconds=ttl_sec),
        )
    )
    db.commit()
    return WebSocketTicketResponse(
        ticket=raw,
        interview_id=interview_id,
        expires_in_seconds=ttl_sec,
    )


def consume_websocket_ticket(db: Session, raw_ticket: str, interview_id: str) -> User:
    """
    Atomically consumes a single-use WebSocket ticket using a conditional SQL UPDATE
    (`WHERE consumed_at IS NULL AND expires_at >= now`) so concurrent connection races
    can never double-spend the same ticket.
    """
    hashed = _sha256(raw_ticket)
    purpose = f"ws_ticket:{interview_id}"
    now = utc_now()

    stmt = (
        update(AuthActionToken)
        .where(
            AuthActionToken.token_hash == hashed,
            AuthActionToken.purpose == purpose,
            AuthActionToken.consumed_at.is_(None),
            AuthActionToken.expires_at >= now,
        )
        .values(consumed_at=now)
    )
    result = db.execute(stmt)
    db.commit()
    if (result.rowcount or 0) != 1:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid, expired, or already-consumed WebSocket ticket.",
        )

    row = db.scalar(
        select(AuthActionToken).where(
            AuthActionToken.token_hash == hashed,
            AuthActionToken.purpose == purpose,
        )
    )
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid WebSocket ticket.",
        )
    user = db.scalar(select(User).where(User.id == row.user_id))
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive.")
    return user
