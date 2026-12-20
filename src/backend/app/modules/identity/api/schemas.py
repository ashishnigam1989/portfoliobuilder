"""Identity HTTP bodies."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.schemas import StrictRequestModel

CareerStage = Literal[
    "STUDENT",
    "FRESHER",
    "WORKING_PROFESSIONAL",
    "DEVELOPER",
    "DESIGNER",
    "FREELANCER",
    "CONSULTANT",
    "FOUNDER",
    "OTHER",
]


class RegisterRequest(StrictRequestModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=12, max_length=200)
    full_name: str = Field(min_length=1, max_length=120)
    initial_career_stage: CareerStage | None = None


class LoginRequest(StrictRequestModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=200)


class TokenRequest(StrictRequestModel):
    token: str = Field(min_length=16, max_length=128)


class PasswordResetConfirm(StrictRequestModel):
    token: str = Field(min_length=16, max_length=128)
    password: str = Field(min_length=12, max_length=200)


class EmailRequest(StrictRequestModel):
    email: str = Field(min_length=3, max_length=320)


class UpdateMeRequest(StrictRequestModel):
    full_name: str = Field(min_length=1, max_length=120)
    version: int | None = None


class ChangePasswordRequest(StrictRequestModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=12, max_length=200)


class StepUpVerifyRequest(StrictRequestModel):
    method: Literal["PASSWORD", "CHALLENGE"] = "PASSWORD"
    password: str | None = None
    challenge_code: str | None = None


class AccountDeletionRequest(StrictRequestModel):
    confirmation_slug: str = Field(min_length=1, max_length=320)
    reason: str = Field(min_length=1, max_length=200)


class OAuthCallbackRequest(StrictRequestModel):
    code: str = Field(min_length=1, max_length=2048)
    state: str = Field(min_length=1, max_length=512)


class UserPublic(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: UUID
    email_display: str
    full_name: str
    email_verified: bool
    status: str
    platform_role: str | None
    version: int
    created_at: datetime


class SessionPublic(BaseModel):
    model_config = ConfigDict(extra="ignore")

    session_id: UUID | None
    csrf_token: str
    expires_at: datetime
    step_up_verified_at: datetime | None


class WorkspaceBrief(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: UUID
    slug: str
    display_name: str
    workspace_kind: str
    role: str
    primary_profile_id: UUID | None = None


class AuthSessionResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    user: UserPublic
    session: SessionPublic
    workspaces: list[WorkspaceBrief] = []
    default_workspace: WorkspaceBrief | None = None
