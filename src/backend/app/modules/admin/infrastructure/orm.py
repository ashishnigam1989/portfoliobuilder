"""Reserved handles and moderation cases. Admin screens edit them in M7."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.columns import created_at_column, updated_at_column, uuid_pk, version_column
from app.core.db import Base


class SystemReservedHandle(Base):
    __tablename__ = "system_reserved_handles"
    __table_args__ = (
        CheckConstraint(
            "handle_normalized = lower(handle_normalized)",
            name="ck_system_reserved_handles_lower",
        ),
        CheckConstraint(
            "reservation_scope IN ('BOTH', 'PATH_ONLY', 'SUBDOMAIN_ONLY')",
            name="ck_system_reserved_handles_scope",
        ),
    )

    handle_normalized: Mapped[str] = mapped_column(String(63), primary_key=True)
    reservation_scope: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default=text("'BOTH'")
    )
    category: Mapped[str] = mapped_column(String(32))
    reason: Mapped[str] = mapped_column(String(200))
    is_system_locked: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class ModerationCase(Base):
    __tablename__ = "moderation_cases"
    __table_args__ = (
        CheckConstraint(
            "source IN ('PUBLIC_REPORT', 'STAFF')",
            name="ck_moderation_cases_source",
        ),
        CheckConstraint(
            "reason_category IN ('PHISHING', 'MALWARE', 'IMPERSONATION', "
            "'ILLEGAL_CONTENT', 'SPAM', 'OTHER')",
            name="ck_moderation_cases_reason",
        ),
        CheckConstraint(
            "status IN ('OPEN', 'UNDER_REVIEW', 'ACTIONED_SUSPENDED', 'DISMISSED', 'RESTORED')",
            name="ck_moderation_cases_status",
        ),
        CheckConstraint(
            "status NOT IN ('ACTIONED_SUSPENDED', 'DISMISSED', 'RESTORED') "
            "OR (assigned_admin_id IS NOT NULL AND resolution_justification IS NOT NULL)",
            name="ck_moderation_cases_resolution",
        ),
        CheckConstraint("version >= 1", name="ck_moderation_cases_version"),
        Index(
            "ix_moderation_cases_queue",
            "status",
            text("created_at DESC"),
            text("id DESC"),
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    case_number: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        unique=True,
        server_default=text("nextval('moderation_cases_case_number_seq')"),
    )
    target_workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE")
    )
    target_portfolio_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("portfolios.id", ondelete="SET NULL")
    )
    target_custom_domain_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("custom_domains.id", ondelete="SET NULL")
    )
    source: Mapped[str] = mapped_column(String(24))
    reason_category: Mapped[str] = mapped_column(String(32))
    reporter_notes: Mapped[str | None] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(28), nullable=False, server_default=text("'OPEN'"))
    action_taken: Mapped[str | None] = mapped_column(String(40))
    assigned_admin_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    resolution_justification: Mapped[str | None] = mapped_column(String(1000))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()
