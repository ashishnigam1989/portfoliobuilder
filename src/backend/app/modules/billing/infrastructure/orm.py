"""Billing tables and seed targets (DOC-P4-02 Sec. 10). No prices live in Python."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import CHAR, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.columns import created_at_column, updated_at_column, uuid_pk, version_column
from app.core.db import Base

_JSON = text("'{\"schema_version\": 1}'::jsonb")
_LIMIT = (
    "(limit_type = 'BOOLEAN' AND boolean_value IS NOT NULL AND integer_value IS NULL) OR "
    "(limit_type = 'INTEGER_CAP' AND integer_value IS NOT NULL AND integer_value >= 0 "
    "AND boolean_value IS NULL) OR "
    "(limit_type = 'UNLIMITED' AND boolean_value IS NULL AND integer_value IS NULL)"
)


class BillingPlan(Base):
    __tablename__ = "billing_plans"
    __table_args__ = (
        CheckConstraint("version >= 1", name="ck_billing_plans_version"),
        CheckConstraint(
            "plan_scope IN ('B2C_WORKSPACE', 'B2B_ORGANIZATION')",
            name="ck_billing_plans_plan_scope",
        ),
        UniqueConstraint("plan_code", name="uq_billing_plans_plan_code"),
        Index(
            "uq_billing_plans_default_fallback",
            "plan_scope",
            unique=True,
            postgresql_where=text("is_default_fallback = true"),
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    plan_code: Mapped[str] = mapped_column(String(48), nullable=False)
    plan_scope: Mapped[str] = mapped_column(String(24), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    is_default_fallback: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    provider_product_mappings_jsonb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_JSON
    )
    metadata_jsonb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_JSON
    )
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class PlanEntitlement(Base):
    __tablename__ = "plan_entitlements"
    __table_args__ = (
        UniqueConstraint("plan_id", "capability_key", name="uq_plan_entitlements_plan_capability"),
        CheckConstraint("version >= 1", name="ck_plan_entitlements_version"),
        CheckConstraint(
            "limit_type IN ('BOOLEAN', 'INTEGER_CAP', 'UNLIMITED')",
            name="ck_plan_entitlements_limit_type",
        ),
        CheckConstraint(_LIMIT, name="ck_plan_entitlements_value"),
    )

    id: Mapped[UUID] = uuid_pk()
    plan_id: Mapped[UUID] = mapped_column(
        ForeignKey("billing_plans.id", ondelete="CASCADE"), nullable=False
    )
    capability_key: Mapped[str] = mapped_column(String(64), nullable=False)
    limit_type: Mapped[str] = mapped_column(String(24), nullable=False)
    boolean_value: Mapped[bool | None] = mapped_column(Boolean)
    integer_value: Mapped[int | None] = mapped_column(BigInteger)
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class WorkspaceEntitlementOverride(Base):
    __tablename__ = "workspace_entitlement_overrides"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id", "capability_key", name="uq_workspace_entitlement_overrides_capability"
        ),
        CheckConstraint("version >= 1", name="ck_workspace_entitlement_overrides_version"),
        CheckConstraint(
            "limit_type IN ('BOOLEAN', 'INTEGER_CAP', 'UNLIMITED')",
            name="ck_workspace_entitlement_overrides_limit_type",
        ),
        CheckConstraint(_LIMIT, name="ck_workspace_entitlement_overrides_value"),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    capability_key: Mapped[str] = mapped_column(String(64), nullable=False)
    limit_type: Mapped[str] = mapped_column(String(24), nullable=False)
    boolean_value: Mapped[bool | None] = mapped_column(Boolean)
    integer_value: Mapped[int | None] = mapped_column(BigInteger)
    reason: Mapped[str] = mapped_column(String(200), nullable=False)
    granted_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class Subscription(Base):
    __tablename__ = "subscriptions"
    __table_args__ = (
        CheckConstraint("version >= 1", name="ck_subscriptions_version"),
        CheckConstraint(
            "(billing_scope = 'WORKSPACE' AND workspace_id IS NOT NULL "
            "AND organization_id IS NULL) OR "
            "(billing_scope = 'ORGANIZATION' AND organization_id IS NOT NULL "
            "AND workspace_id IS NULL)",
            name="ck_subscriptions_scope",
        ),
        CheckConstraint(
            "payment_provider IN ('RAZORPAY', 'STRIPE', 'INTERNAL_DEFAULT', 'MANUAL_INVOICE')",
            name="ck_subscriptions_payment_provider",
        ),
        CheckConstraint(
            "status IN ('TRIALING', 'ACTIVE', 'PAST_DUE', 'GRACE_PERIOD', 'CANCELED', 'EXPIRED')",
            name="ck_subscriptions_status",
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    billing_scope: Mapped[str] = mapped_column(String(24), nullable=False)
    workspace_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE")
    )
    organization_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    plan_id: Mapped[UUID] = mapped_column(
        ForeignKey("billing_plans.id", ondelete="RESTRICT"), nullable=False
    )
    payment_provider: Mapped[str] = mapped_column(String(24), nullable=False)
    provider_customer_id: Mapped[str | None] = mapped_column(String(128))
    provider_subscription_id: Mapped[str | None] = mapped_column(String(128))
    currency_code: Mapped[str] = mapped_column(
        CHAR(3), nullable=False, server_default=text("'INR'")
    )
    billing_country_code: Mapped[str] = mapped_column(
        CHAR(2), nullable=False, server_default=text("'IN'")
    )
    seat_quantity: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    tax_identifier_jsonb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_JSON
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    current_period_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    current_period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    grace_period_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancel_at_period_end: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    last_provider_event_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class PaymentWebhookEvent(Base):
    __tablename__ = "payment_webhook_events"
    __table_args__ = (
        UniqueConstraint(
            "payment_provider", "provider_event_id", name="uq_payment_webhook_events_provider_event"
        ),
        CheckConstraint(
            "payment_provider IN ('RAZORPAY', 'STRIPE')",
            name="ck_payment_webhook_events_provider",
        ),
        CheckConstraint(
            "processing_status IN ("
            "'RECEIVED', 'PROCESSING', 'PROCESSED', 'IGNORED_STALE', 'FAILED_DEAD_LETTER')",
            name="ck_payment_webhook_events_status",
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    payment_provider: Mapped[str] = mapped_column(String(24), nullable=False)
    provider_event_id: Mapped[str] = mapped_column(String(160), nullable=False)
    event_type: Mapped[str] = mapped_column(String(120), nullable=False)
    provider_created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    signature_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    payload_jsonb: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    processing_status: Mapped[str] = mapped_column(
        String(28), nullable=False, server_default=text("'RECEIVED'")
    )
    attempt_count: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default=text("0")
    )
    error_detail: Mapped[str | None] = mapped_column(String(500))
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class BillingInvoice(Base):
    __tablename__ = "billing_invoices"
    __table_args__ = (
        UniqueConstraint(
            "payment_provider", "provider_invoice_id", name="uq_billing_invoices_provider_invoice"
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    subscription_id: Mapped[UUID] = mapped_column(
        ForeignKey("subscriptions.id", ondelete="RESTRICT"), nullable=False
    )
    workspace_id: Mapped[UUID | None] = mapped_column()
    organization_id: Mapped[UUID | None] = mapped_column()
    payment_provider: Mapped[str] = mapped_column(String(24), nullable=False)
    provider_invoice_id: Mapped[str] = mapped_column(String(160), nullable=False)
    currency_code: Mapped[str] = mapped_column(CHAR(3), nullable=False)
    subtotal_minor_units: Mapped[int] = mapped_column(BigInteger, nullable=False)
    tax_minor_units: Mapped[int] = mapped_column(BigInteger, nullable=False)
    total_minor_units: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    hosted_invoice_url: Mapped[str | None] = mapped_column(String(512))
    tax_metadata_jsonb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_JSON
    )
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_column()
