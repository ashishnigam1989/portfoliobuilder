"""Draft portfolio tables. Published snapshots stay in M4."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.columns import created_at_column, updated_at_column, uuid_pk, version_column
from app.core.db import Base

_JSON = text("'{\"schema_version\": 1}'::jsonb")
_SEO = text('\'{"schema_version": 1, "robots_index": true}\'::jsonb')
_SLOTS = (
    "'HERO', 'SUMMARY', 'EXPERIENCE', 'PROJECTS', 'SKILLS', 'EDUCATION', "
    "'CERTIFICATIONS', 'PUBLICATIONS', 'ACHIEVEMENTS', 'SERVICES', 'TESTIMONIALS', "
    "'CUSTOM', 'CONTACT'"
)
_VISIBILITY = "'DRAFT_PRIVATE', 'PUBLISHED_PUBLIC', 'UNLISTED_SHARED', 'SUSPENDED_MODERATION'"
_URL_MODES = "'PATH', 'SUBDOMAIN', 'CUSTOM_DOMAIN'"


def _json_object(column: str, limit: int, name: str) -> CheckConstraint:
    return CheckConstraint(
        f"jsonb_typeof({column}) = 'object' AND octet_length(({column})::text) <= {limit}",
        name=name,
    )


class Portfolio(Base):
    __tablename__ = "portfolios"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_portfolios_workspace_id"),
        CheckConstraint(f"visibility_mode IN ({_VISIBILITY})", name="ck_portfolios_visibility"),
        CheckConstraint(f"canonical_url_mode IN ({_URL_MODES})", name="ck_portfolios_url_mode"),
        CheckConstraint(
            "visibility_mode <> 'PUBLISHED_PUBLIC' OR active_published_version_id IS NOT NULL",
            name="ck_portfolios_published_pin",
        ),
        CheckConstraint("version >= 1", name="ck_portfolios_version"),
        _json_object("theme_tokens_jsonb", 16384, "ck_portfolios_theme_tokens"),
        _json_object("seo_settings_jsonb", 16384, "ck_portfolios_seo"),
        ForeignKeyConstraint(
            ["workspace_id", "profile_id"],
            ["professional_profiles.workspace_id", "professional_profiles.id"],
            ondelete="RESTRICT",
            name="fk_portfolios_profile",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "active_published_version_id"],
            ["published_versions.workspace_id", "published_versions.id"],
            ondelete="SET NULL (active_published_version_id)",
            deferrable=True,
            initially="DEFERRED",
            name="fk_portfolios_active_published_version",
        ),
        Index(
            "ix_portfolios_ws_list",
            "workspace_id",
            text("updated_at DESC"),
            text("id DESC"),
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    profile_id: Mapped[UUID] = mapped_column()
    title: Mapped[str] = mapped_column(String(140))
    template_id: Mapped[UUID] = mapped_column(ForeignKey("templates.id", ondelete="RESTRICT"))
    pinned_template_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("template_versions.id", ondelete="RESTRICT")
    )
    visibility_mode: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default=text("'DRAFT_PRIVATE'")
    )
    canonical_url_mode: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default=text("'PATH'")
    )
    active_published_version_id: Mapped[UUID | None] = mapped_column()
    theme_tokens_jsonb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_JSON
    )
    seo_settings_jsonb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_SEO
    )
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class PortfolioSectionConfig(Base):
    __tablename__ = "portfolio_section_configs"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_portfolio_section_configs_workspace_id"),
        UniqueConstraint(
            "portfolio_id",
            "section_slot_key",
            "custom_section_id",
            name="uq_portfolio_section_slot",
            postgresql_nulls_not_distinct=True,
        ),
        CheckConstraint(
            f"section_slot_key IN ({_SLOTS})",
            name="ck_portfolio_sections_slot",
        ),
        CheckConstraint("version >= 1", name="ck_portfolio_sections_version"),
        ForeignKeyConstraint(
            ["workspace_id", "portfolio_id"],
            ["portfolios.workspace_id", "portfolios.id"],
            ondelete="CASCADE",
            name="fk_portfolio_sections_portfolio",
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    portfolio_id: Mapped[UUID] = mapped_column()
    section_slot_key: Mapped[str] = mapped_column(String(40))
    custom_section_id: Mapped[UUID | None] = mapped_column()
    display_title_override: Mapped[str | None] = mapped_column(String(100))
    layout_variant: Mapped[str | None] = mapped_column(String(40))
    is_visible: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class PortfolioItemSelection(Base):
    __tablename__ = "portfolio_item_selections"
    __table_args__ = (
        UniqueConstraint(
            "section_config_id",
            "source_entity_type",
            "source_entity_id",
            name="uq_portfolio_item_source",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "portfolio_id"],
            ["portfolios.workspace_id", "portfolios.id"],
            ondelete="CASCADE",
            name="fk_portfolio_items_portfolio",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "section_config_id"],
            ["portfolio_section_configs.workspace_id", "portfolio_section_configs.id"],
            ondelete="CASCADE",
            name="fk_portfolio_items_section",
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    portfolio_id: Mapped[UUID] = mapped_column()
    section_config_id: Mapped[UUID] = mapped_column()
    source_entity_type: Mapped[str] = mapped_column(String(40))
    source_entity_id: Mapped[UUID] = mapped_column()
    is_visible: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    is_featured: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    created_at: Mapped[datetime] = created_at_column()


class PortfolioCopyOverride(Base):
    __tablename__ = "portfolio_copy_overrides"
    __table_args__ = (
        UniqueConstraint(
            "portfolio_id",
            "target_entity_type",
            "target_entity_id",
            "field_key",
            name="uq_portfolio_copy_override",
            postgresql_nulls_not_distinct=True,
        ),
        CheckConstraint("version >= 1", name="ck_portfolio_overrides_version"),
        _json_object("override_payload_jsonb", 16384, "ck_portfolio_overrides_payload"),
        ForeignKeyConstraint(
            ["workspace_id", "portfolio_id"],
            ["portfolios.workspace_id", "portfolios.id"],
            ondelete="CASCADE",
            name="fk_portfolio_overrides_portfolio",
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    portfolio_id: Mapped[UUID] = mapped_column()
    target_entity_type: Mapped[str] = mapped_column(String(40))
    target_entity_id: Mapped[UUID | None] = mapped_column()
    field_key: Mapped[str] = mapped_column(String(64))
    override_payload_jsonb: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    based_on_profile_version: Mapped[int] = mapped_column(Integer)
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()
