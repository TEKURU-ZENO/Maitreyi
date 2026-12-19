from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SupportedRole = Literal[
    "SDE",
    "Frontend",
    "Backend",
    "Full-Stack",
    "AI/ML",
    "Data Engineering",
    "DevOps",
    "Cybersecurity",
]


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=160)
    target_role: SupportedRole = "SDE"
    experience_level: Literal["Fresher", "Junior", "Intermediate", "Senior"] = "Fresher"
    primary_language: Literal["python", "javascript", "java", "cpp"] = "python"
    account_role: Literal["candidate", "recruiter"] = "candidate"

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@")[-1]:
            raise ValueError("Invalid email address")
        return cleaned


class LoginRequest(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=16)


class PasswordResetRequestPayload(BaseModel):
    email: str

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class PasswordResetConfirmPayload(BaseModel):
    token: str = Field(..., min_length=16)
    new_password: str = Field(..., min_length=8, max_length=128)


class EmailVerifyConfirmPayload(BaseModel):
    token: str = Field(..., min_length=16)


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    full_name: str
    role: str = "candidate"
    email_verified: bool = False
    target_role: str
    experience_level: str
    primary_language: str
    created_at: datetime


class AuthTokenResponse(BaseModel):
    access_token: str
    refresh_token: str | None = None
    verification_token_preview: str | None = None
    token_type: str = "bearer"
    user: UserSummary


class SessionInfoResponse(BaseModel):
    id: str
    family_id: str
    user_agent: str | None = None
    ip_address: str | None = None
    expires_at: datetime
    revoked_at: datetime | None = None
    created_at: datetime


class ActionTokenDispatchResponse(BaseModel):
    status: str
    message: str
    dev_token: str | None = None


class WebSocketTicketRequest(BaseModel):
    interview_id: str = Field(..., min_length=4, max_length=64)


class WebSocketTicketResponse(BaseModel):
    ticket: str
    interview_id: str
    expires_in_seconds: int
