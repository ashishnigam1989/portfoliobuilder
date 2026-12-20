"""Append-only audit ledger, partitioned by month (DOC-P4-02 Sec. 11.3)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CHAR, CheckConstraint, DateTime, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

_JSON = text("'{\"schema_version\": 1}'::jsonb")


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        CheckConstraint(
            "actor_type IN ('USER', 'PLATFORM_ADMIN', 'SUPPORT_ADMIN', 'SYSTEM_WORKER', 'WEBHOOK')",
            name="ck_audit_logs_actor_type",
        ),
        CheckConstraint(
            "actor_type NOT IN ('PLATFORM_ADMIN', 'SUPPORT_ADMIN') OR "
            "(ticket_or_reason_code IS NOT NULL AND "
            "char_length(btrim(ticket_or_reason_code)) >= 3)",
            name="ck_audit_logs_admin_reason",
        ),
        Index("ix_audit_logs_ws_cursor", "workspace_id", "occurred_at", "id"),
        Index("ix_audit_logs_actor_cursor", "actor_user_id", "occurred_at", "id"),
        {"postgresql_partition_by": "RANGE (occurred_at)"},
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), primary_key=True, server_default=text("now()")
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("pb_uuid_v7()"))
    actor_type: Mapped[str] = mapped_column(String(24), nullable=False)
    actor_user_id: Mapped[UUID | None] = mapped_column()
    actor_role: Mapped[str | None] = mapped_column(String(32))
    workspace_id: Mapped[UUID | None] = mapped_column()
    organization_id: Mapped[UUID | None] = mapped_column()
    action_key: Mapped[str] = mapped_column(String(80), nullable=False)
    target_entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    target_entity_id: Mapped[str] = mapped_column(String(128), nullable=False)
    ticket_or_reason_code: Mapped[str | None] = mapped_column(String(120))
    ip_prefix: Mapped[str | None] = mapped_column(String(64))
    correlation_id: Mapped[UUID] = mapped_column(nullable=False)
    trace_id: Mapped[str | None] = mapped_column(CHAR(32))
    metadata_jsonb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_JSON
    )
