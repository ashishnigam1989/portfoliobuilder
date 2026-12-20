"""Identity tables (DOC-P4-02 Sec. 2)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.columns import created_at_column, updated_at_column, uuid_pk, version_column
from app.core.db import Base

_USER_STATUS = "'PENDING_VERIFICATION', 'ACTIVE', 'SUSPENDED', 'PENDING_DELETION', 'PURGED'"
_OAUTH_PROVIDER = "'GOOGLE', 'GITHUB', 'LINKEDIN', 'OIDC_ENTERPRISE', 'SAML_ENTERPRISE'"
_TOKEN_PURPOSE = (
    "'EMAIL_VERIFY', 'PASSWORD_RESET', 'MAGIC_LINK', 'STEP_UP_CHALLENGE', 'ACCOUNT_DELETE_CONFIRM'"
)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("version >= 1", name="ck_users_version"),
        CheckConstraint(
            "email_normalized = lower(btrim(email_normalized)) "
            "AND position('@' in email_normalized) > 1",
            name="ck_users_email_normalized",
        ),
        CheckConstraint(f"status IN ({_USER_STATUS})", name="ck_users_status"),
        CheckConstraint(
            "platform_role IS NULL OR platform_role IN ('PLATFORM_ADMIN', 'SUPPORT_ADMIN')",
            name="ck_users_platform_role",
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    email_normalized: Mapped[str] = mapped_column(String(320), nullable=False, unique=True)
    email_display: Mapped[str] = mapped_column(String(320), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default=text("'PENDING_VERIFICATION'")
    )
    platform_role: Mapped[str | None] = mapped_column(String(32))
    session_epoch: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    last_sign_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deletion_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class UserCredential(Base):
    __tablename__ = "user_credentials"
    __table_args__ = (
        CheckConstraint("version >= 1", name="ck_user_credentials_version"),
        CheckConstraint(
            "password_hash LIKE '$argon2id$%'",
            name="ck_user_credentials_password_hash",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    hash_params_version: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default=text("1")
    )
    failed_attempt_count: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default=text("0")
    )
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    password_changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class OAuthAccount(Base):
    __tablename__ = "oauth_accounts"
    __table_args__ = (
        UniqueConstraint(
            "provider", "provider_subject_id", name="uq_oauth_accounts_provider_subject"
        ),
        CheckConstraint(f"provider IN ({_OAUTH_PROVIDER})", name="ck_oauth_accounts_provider"),
    )

    id: Mapped[UUID] = uuid_pk()
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    provider_subject_id: Mapped[str] = mapped_column(String(255), nullable=False)
    provider_email_normalized: Mapped[str | None] = mapped_column(String(320))
    organization_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    __table_args__ = (
        CheckConstraint("expires_at > created_at", name="ck_auth_sessions_expires_at"),
    )

    id: Mapped[UUID] = uuid_pk()
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_sha256: Mapped[str] = mapped_column(CHAR(64), nullable=False, unique=True)
    session_epoch_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    csrf_secret_hmac: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    ip_prefix: Mapped[str | None] = mapped_column(String(64))
    user_agent_summary: Mapped[str | None] = mapped_column(String(160))
    step_up_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_active_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoke_reason: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = created_at_column()


class VerificationToken(Base):
    __tablename__ = "verification_tokens"
    __table_args__ = (
        CheckConstraint(f"purpose IN ({_TOKEN_PURPOSE})", name="ck_verification_tokens_purpose"),
    )

    id: Mapped[UUID] = uuid_pk()
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    purpose: Mapped[str] = mapped_column(String(32), nullable=False)
    token_sha256: Mapped[str] = mapped_column(CHAR(64), nullable=False, unique=True)
    target_email_normalized: Mapped[str | None] = mapped_column(String(320))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_column()
