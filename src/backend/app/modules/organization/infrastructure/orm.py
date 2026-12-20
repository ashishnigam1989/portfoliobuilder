"""Organization seam tables (DOC-P4-02 Sec. 3.5-3.9). Product flows stay closed."""

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.columns import created_at_column, updated_at_column, uuid_pk, version_column
from app.core.db import Base

_JSON = text("'{\"schema_version\": 1}'::jsonb")
_SLUG = r"slug_normalized ~ '^[a-z0-9]([a-z0-9-]{1,61}[a-z0-9])?$'"
_ORG_ROLE = "'ORG_ADMIN', 'ORG_REVIEWER', 'ORG_MEMBER'"


class Organization(Base):
    __tablename__ = "organizations"
    __table_args__ = (
        CheckConstraint("version >= 1", name="ck_organizations_version"),
        CheckConstraint(_SLUG, name="ck_organizations_slug_normalized"),
        CheckConstraint(
            "org_type IN ('UNIVERSITY', 'COLLEGE', 'BOOTCAMP', 'COMPANY', 'AGENCY', 'OTHER')",
            name="ck_organizations_org_type",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'SUSPENDED', 'ARCHIVED')",
            name="ck_organizations_status",
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    slug_normalized: Mapped[str] = mapped_column(String(63), nullable=False, unique=True)
    legal_name: Mapped[str] = mapped_column(String(200), nullable=False)
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    org_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default=text("'ACTIVE'"))
    verified_institutional_domain: Mapped[str | None] = mapped_column(String(253))
    branding_jsonb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_JSON
    )
    sso_config_jsonb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_JSON
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class OrganizationMembership(Base):
    __tablename__ = "organization_memberships"
    __table_args__ = (
        UniqueConstraint("organization_id", "user_id", name="uq_organization_memberships_org_user"),
        CheckConstraint("version >= 1", name="ck_organization_memberships_version"),
        CheckConstraint(f"org_role IN ({_ORG_ROLE})", name="ck_organization_memberships_org_role"),
        CheckConstraint(
            "status IN ('ACTIVE', 'ALUMNI_DETACHED', 'REVOKED')",
            name="ck_organization_memberships_status",
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    org_role: Mapped[str] = mapped_column(String(24), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default=text("'ACTIVE'"))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class Cohort(Base):
    __tablename__ = "cohorts"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_cohorts_organization_id_id"),
        UniqueConstraint("organization_id", "code", name="uq_cohorts_organization_code"),
        CheckConstraint("version >= 1", name="ck_cohorts_version"),
        CheckConstraint(
            "status IN ('UPCOMING', 'ACTIVE', 'GRADUATED', 'ARCHIVED')",
            name="ck_cohorts_status",
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(48), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    graduation_or_end_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default=text("'ACTIVE'"))
    settings_jsonb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_JSON
    )
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class CohortPlacement(Base):
    __tablename__ = "cohort_placements"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id", "cohort_id"],
            ["cohorts.organization_id", "cohorts.id"],
            ondelete="CASCADE",
            name="fk_cohort_placements_cohort",
        ),
        UniqueConstraint(
            "cohort_id", "affiliated_workspace_id", name="uq_cohort_placements_cohort_workspace"
        ),
        CheckConstraint("version >= 1", name="ck_cohort_placements_version"),
        CheckConstraint(
            "readiness_status IN ("
            "'ONBOARDING', 'IN_PROGRESS', 'SUBMITTED_FOR_REVIEW', "
            "'CHANGES_REQUESTED', 'PLACEMENT_READY')",
            name="ck_cohort_placements_readiness_status",
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    cohort_id: Mapped[UUID] = mapped_column(nullable=False)
    member_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    affiliated_workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    assigned_reviewer_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    readiness_status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default=text("'ONBOARDING'")
    )
    consent_granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    detached_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class OrganizationInvitation(Base):
    __tablename__ = "organization_invitations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id", "cohort_id"],
            ["cohorts.organization_id", "cohorts.id"],
            ondelete="CASCADE",
            name="fk_organization_invitations_cohort",
        ),
        CheckConstraint(f"org_role IN ({_ORG_ROLE})", name="ck_organization_invitations_org_role"),
        CheckConstraint(
            "status IN ('PENDING', 'ACCEPTED', 'REVOKED', 'EXPIRED')",
            name="ck_organization_invitations_status",
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    cohort_id: Mapped[UUID | None] = mapped_column()
    invitee_email_normalized: Mapped[str] = mapped_column(String(320), nullable=False)
    org_role: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default=text("'ORG_MEMBER'")
    )
    token_sha256: Mapped[str] = mapped_column(CHAR(64), nullable=False, unique=True)
    batch_upload_id: Mapped[UUID | None] = mapped_column()
    invited_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default=text("'PENDING'")
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_column()
