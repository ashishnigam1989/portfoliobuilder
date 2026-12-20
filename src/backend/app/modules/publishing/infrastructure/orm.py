"""Publishing tables for Mode A, Mode B, and the fail-closed custom-domain seam."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CHAR,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.columns import created_at_column, updated_at_column, uuid_pk, version_column
from app.core.db import Base

_SLUG_RE = r"^[a-z0-9]([a-z0-9-]{1,38}[a-z0-9])?$"
_DOMAIN_STATUS = (
    "'PENDING_DNS', 'VERIFYING', 'PROVISIONING_TLS', 'ACTIVE', 'DEGRADED', "
    "'FAILED_TLS', 'EXPIRED', 'REVOKED'"
)


def _json_object(column: str, limit: int, name: str) -> CheckConstraint:
    return CheckConstraint(
        f"jsonb_typeof({column}) = 'object' AND octet_length(({column})::text) <= {limit}",
        name=name,
    )


class PublishedVersion(Base):
    __tablename__ = "published_versions"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_published_versions_workspace_id"),
        UniqueConstraint("portfolio_id", "version_number", name="uq_published_versions_number"),
        CheckConstraint("version_number >= 1", name="ck_published_versions_number"),
        CheckConstraint(
            "jsonb_typeof(snapshot_payload_jsonb) = 'object' "
            "AND (snapshot_payload_jsonb ? 'schema_version') "
            "AND jsonb_typeof(snapshot_payload_jsonb -> 'schema_version') = 'number' "
            "AND octet_length((snapshot_payload_jsonb)::text) <= 524288",
            name="ck_published_versions_snapshot_envelope",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "portfolio_id"],
            ["portfolios.workspace_id", "portfolios.id"],
            ondelete="CASCADE",
            name="fk_published_versions_portfolio",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "rollback_source_version_id"],
            ["published_versions.workspace_id", "published_versions.id"],
            ondelete="SET NULL (rollback_source_version_id)",
            name="fk_published_versions_rollback_source",
        ),
        Index(
            "ix_published_versions_history",
            "workspace_id",
            "portfolio_id",
            text("version_number DESC"),
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    portfolio_id: Mapped[UUID] = mapped_column()
    version_number: Mapped[int] = mapped_column(Integer)
    template_id: Mapped[UUID] = mapped_column(ForeignKey("templates.id", ondelete="RESTRICT"))
    template_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("template_versions.id", ondelete="RESTRICT")
    )
    semver_string: Mapped[str] = mapped_column(String(32))
    renderer_key: Mapped[str] = mapped_column(String(80))
    snapshot_schema_version: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default=text("1")
    )
    snapshot_payload_jsonb: Mapped[dict[str, object]] = mapped_column(JSONB)
    content_checksum_sha256: Mapped[str] = mapped_column(CHAR(64))
    rollback_source_version_id: Mapped[UUID | None] = mapped_column()
    published_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class SlugReservation(Base):
    __tablename__ = "slug_reservations"
    __table_args__ = (
        CheckConstraint(
            f"slug_normalized ~ '{_SLUG_RE}' AND slug_normalized NOT LIKE '%--%'",
            name="ck_slug_reservations_format",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'COOLDOWN_REDIRECT', 'RELEASED')",
            name="ck_slug_reservations_status",
        ),
        CheckConstraint("version >= 1", name="ck_slug_reservations_version"),
        ForeignKeyConstraint(
            ["workspace_id", "portfolio_id"],
            ["portfolios.workspace_id", "portfolios.id"],
            ondelete="SET NULL (portfolio_id)",
            name="fk_slug_reservations_portfolio",
        ),
        Index(
            "uq_slug_reservations_active",
            "slug_normalized",
            unique=True,
            postgresql_where=text("status IN ('ACTIVE', 'COOLDOWN_REDIRECT')"),
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    portfolio_id: Mapped[UUID | None] = mapped_column()
    slug_normalized: Mapped[str] = mapped_column(String(40))
    enable_path_mode: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    enable_subdomain_mode: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default=text("'ACTIVE'"))
    redirect_to_slug: Mapped[str | None] = mapped_column(String(40))
    cooldown_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class CustomDomain(Base):
    __tablename__ = "custom_domains"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_custom_domains_workspace_id"),
        CheckConstraint(f"status IN ({_DOMAIN_STATUS})", name="ck_custom_domains_status"),
        CheckConstraint(
            "tls_tier IN ('TIER1_CLOUDFRONT_ACM', 'TIER2_NLB_ACME')",
            name="ck_custom_domains_tls_tier",
        ),
        CheckConstraint(
            "domain_role IN ('PRIMARY_WWW', 'APEX_REDIRECT', 'SUBDOMAIN')",
            name="ck_custom_domains_role",
        ),
        CheckConstraint(
            "status <> 'ACTIVE' OR (verified_at IS NOT NULL AND tls_issued_at IS NOT NULL)",
            name="ck_custom_domains_active_verified",
        ),
        CheckConstraint("version >= 1", name="ck_custom_domains_version"),
        CheckConstraint(
            "hostname_normalized = lower(hostname_normalized)",
            name="ck_custom_domains_hostname_lower",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "portfolio_id"],
            ["portfolios.workspace_id", "portfolios.id"],
            ondelete="CASCADE",
            name="fk_custom_domains_portfolio",
        ),
        Index(
            "uq_custom_domains_active_host",
            "hostname_normalized",
            unique=True,
            postgresql_where=text("status NOT IN ('REVOKED', 'EXPIRED')"),
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    portfolio_id: Mapped[UUID] = mapped_column()
    hostname_normalized: Mapped[str] = mapped_column(String(253))
    domain_role: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default=text("'PRIMARY_WWW'")
    )
    tls_tier: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default=text("'TIER1_CLOUDFRONT_ACM'")
    )
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default=text("'PENDING_DNS'")
    )
    txt_challenge_name: Mapped[str] = mapped_column(String(253))
    txt_challenge_value: Mapped[str] = mapped_column(String(128))
    expected_cname_target: Mapped[str] = mapped_column(String(253))
    acm_certificate_arn: Mapped[str | None] = mapped_column(String(255))
    acm_validation_cname_jsonb: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    cf_distribution_tenant_id: Mapped[str | None] = mapped_column(String(128))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    tls_issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    tls_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_check_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failure_reason_code: Mapped[str | None] = mapped_column(String(64))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class SharedAccessLink(Base):
    """Table only. Routes stay unmounted while OQ-PUB-05 is Open."""

    __tablename__ = "shared_access_links"
    __table_args__ = (
        UniqueConstraint("token_sha256", name="uq_shared_access_links_token"),
        CheckConstraint(
            "target_type IN ('PORTFOLIO', 'RESUME_VERSION')",
            name="ck_shared_access_links_target",
        ),
        CheckConstraint("version >= 1", name="ck_shared_access_links_version"),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    target_type: Mapped[str] = mapped_column(String(24))
    target_id: Mapped[UUID] = mapped_column()
    token_sha256: Mapped[str] = mapped_column(CHAR(64))
    passphrase_argon2_hash: Mapped[str | None] = mapped_column(Text)
    label: Mapped[str | None] = mapped_column(String(100))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    view_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class PublishingCacheOutbox(Base):
    """A committed publish keeps this row when the edge job cannot be enqueued."""

    __tablename__ = "publishing_cache_outbox"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'ENQUEUED', 'DONE')",
            name="ck_publishing_cache_outbox_status",
        ),
        _json_object("payload_jsonb", 16384, "ck_publishing_cache_outbox_payload"),
        ForeignKeyConstraint(
            ["workspace_id", "portfolio_id"],
            ["portfolios.workspace_id", "portfolios.id"],
            ondelete="CASCADE",
            name="fk_publishing_cache_outbox_portfolio",
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    portfolio_id: Mapped[UUID] = mapped_column()
    reason: Mapped[str] = mapped_column(String(64))
    payload_jsonb: Mapped[dict[str, object]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default=text("'PENDING'")
    )
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()
