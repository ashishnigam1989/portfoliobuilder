"""Workspace tables (DOC-P4-02 Sec. 3.1-3.4)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CHAR,
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.columns import created_at_column, updated_at_column, uuid_pk, version_column
from app.core.db import Base

_JSON = text("'{\"schema_version\": 1}'::jsonb")
_SLUG = r"slug_normalized ~ '^[a-z0-9]([a-z0-9-]{1,61}[a-z0-9])?$'"


class Workspace(Base):
    __tablename__ = "workspaces"
    __table_args__ = (
        CheckConstraint("version >= 1", name="ck_workspaces_version"),
        CheckConstraint(_SLUG, name="ck_workspaces_slug_normalized"),
        CheckConstraint(
            "workspace_kind IN ('PERSONAL', 'ORGANIZATIONAL')",
            name="ck_workspaces_workspace_kind",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'SUSPENDED_ABUSE', 'ARCHIVED', 'PENDING_DELETION', 'PURGED')",
            name="ck_workspaces_status",
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    slug_normalized: Mapped[str] = mapped_column(String(63), nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    workspace_kind: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default=text("'PERSONAL'")
    )
    owner_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    sponsoring_org_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, server_default=text("'ACTIVE'"))
    settings_jsonb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_JSON
    )
    deletion_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class WorkspaceMembership(Base):
    __tablename__ = "workspace_memberships"

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default=text("'ACTIVE'"))
    granted_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()

    __table_args__ = (
        CheckConstraint("version >= 1", name="ck_workspace_memberships_version"),
        CheckConstraint(
            "role IN ('WS_OWNER', 'WS_EDITOR', 'WS_REVIEWER')",
            name="ck_workspace_memberships_role",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')",
            name="ck_workspace_memberships_status",
        ),
        Index(
            "uq_workspace_memberships_active_owner",
            "workspace_id",
            unique=True,
            postgresql_where=text("role = 'WS_OWNER' AND status = 'ACTIVE'"),
        ),
        Index("uq_workspace_memberships_workspace_user", "workspace_id", "user_id", unique=True),
    )


class WorkspaceInvitation(Base):
    __tablename__ = "workspace_invitations"
    __table_args__ = (
        CheckConstraint(
            "invitee_email_normalized = lower(invitee_email_normalized)",
            name="ck_workspace_invitations_email",
        ),
        CheckConstraint(
            "role IN ('WS_EDITOR', 'WS_REVIEWER')",
            name="ck_workspace_invitations_role",
        ),
        CheckConstraint(
            "status IN ('PENDING', 'ACCEPTED', 'REVOKED', 'EXPIRED')",
            name="ck_workspace_invitations_status",
        ),
        Index(
            "uq_workspace_invitations_pending_email",
            "workspace_id",
            "invitee_email_normalized",
            unique=True,
            postgresql_where=text("status = 'PENDING'"),
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    invitee_email_normalized: Mapped[str] = mapped_column(String(320), nullable=False)
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    token_sha256: Mapped[str] = mapped_column(CHAR(64), nullable=False, unique=True)
    invited_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default=text("'PENDING'")
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class WorkspaceExportJob(Base):
    __tablename__ = "workspace_export_jobs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('QUEUED', 'BUILDING', 'READY', 'FAILED', 'EXPIRED')",
            name="ck_workspace_export_jobs_status",
        ),
        CheckConstraint(
            "file_size_bytes IS NULL OR file_size_bytes >= 0",
            name="ck_workspace_export_jobs_file_size",
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    requested_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default=text("'QUEUED'"))
    private_s3_key: Mapped[str | None] = mapped_column(Text)
    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    checksum_sha256: Mapped[str | None] = mapped_column(CHAR(64))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_column()
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
