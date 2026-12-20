"""AI suggestion tables. The usage ledger is append-only and partitioned by month."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CHAR,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.columns import created_at_column, updated_at_column, uuid_pk, version_column
from app.core.db import Base

_NOTES = text('\'{"schema_version": 1, "tips": []}\'::jsonb')
_REPORT = text('\'{"schema_version": 1}\'::jsonb')


class AIPromptTemplate(Base):
    __tablename__ = "ai_prompt_templates"
    __table_args__ = (
        UniqueConstraint(
            "capability_key", "prompt_version", name="uq_ai_prompt_capability_version"
        ),
        Index(
            "uq_ai_prompt_one_default",
            "capability_key",
            unique=True,
            postgresql_where=text("is_active_default = true"),
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    capability_key: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    system_template_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    output_schema_version: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default=text("1")
    )
    is_active_default: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    created_at: Mapped[datetime] = created_at_column()


class AISuggestion(Base):
    __tablename__ = "ai_suggestions"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_ai_suggestions_workspace_id"),
        CheckConstraint("version >= 1", name="ck_ai_suggestions_version"),
        ForeignKeyConstraint(
            ["workspace_id", "superseded_by_suggestion_id"],
            ["ai_suggestions.workspace_id", "ai_suggestions.id"],
            name="fk_ai_suggestions_superseded_by",
            ondelete="SET NULL",
        ),
        Index(
            "uq_ai_suggestions_one_pending",
            "workspace_id",
            "target_domain",
            "target_parent_id",
            "target_entity_id",
            "target_field_key",
            unique=True,
            postgresql_where=text("status = 'PENDING_REVIEW'"),
        ),
        Index(
            "ix_ai_suggestions_expiry",
            "expires_at",
            postgresql_where=text("status = 'PENDING_REVIEW'"),
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    requested_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    capability_key: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt_template_id: Mapped[UUID] = mapped_column(
        ForeignKey("ai_prompt_templates.id", ondelete="RESTRICT")
    )
    target_domain: Mapped[str] = mapped_column(String(24), nullable=False)
    target_parent_id: Mapped[UUID] = mapped_column(nullable=False)
    target_entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    target_entity_id: Mapped[UUID] = mapped_column(nullable=False)
    target_field_key: Mapped[str] = mapped_column(String(64), nullable=False)
    tone_preset: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="PROFESSIONAL"
    )
    source_facts_snapshot_jsonb: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    suggested_payload_jsonb: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    coaching_notes_jsonb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_NOTES
    )
    validation_report_jsonb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_REPORT
    )
    approved_final_payload_jsonb: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(28), nullable=False, server_default="REQUESTED")
    provider_key: Mapped[str | None] = mapped_column(String(24))
    model_id: Mapped[str | None] = mapped_column(String(80))
    superseded_by_suggestion_id: Mapped[UUID | None] = mapped_column()
    decided_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class AIUsageLedger(Base):
    __tablename__ = "ai_usage_ledger"
    __table_args__ = (
        CheckConstraint("estimated_cost_micros_usd >= 0", name="ck_ai_usage_cost"),
        {"postgresql_partition_by": "RANGE (created_at)"},
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), primary_key=True, server_default=text("now()")
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("pb_uuid_v7()"))
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    organization_id: Mapped[UUID | None] = mapped_column()
    user_id: Mapped[UUID | None] = mapped_column()
    ai_suggestion_id: Mapped[UUID | None] = mapped_column()
    capability_key: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_key: Mapped[str] = mapped_column(String(24), nullable=False)
    is_fallback_attempt: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    model_id: Mapped[str] = mapped_column(String(80), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    cached_input_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    estimated_cost_micros_usd: Mapped[int] = mapped_column(
        BigInteger, nullable=False, server_default=text("0")
    )
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    outcome_status: Mapped[str] = mapped_column(String(32), nullable=False)
    provider_request_id: Mapped[str | None] = mapped_column(String(128))
    correlation_id: Mapped[UUID] = mapped_column(nullable=False)
