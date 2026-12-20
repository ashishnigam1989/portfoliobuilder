"""Media assets and publish pins. Product rows start in M2."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CHAR,
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.columns import created_at_column, updated_at_column, uuid_pk, version_column
from app.core.db import Base

_PURPOSES = (
    "'AVATAR', 'PROJECT_VISUAL', 'CERT_BADGE', 'OG_IMAGE', "
    "'TESTIMONIAL_AVATAR', 'RESUME_IMPORT_DOC'"
)
_STATUSES = (
    "'PENDING_UPLOAD', 'VALIDATING', 'READY_PRIVATE', 'REJECTED_SECURITY', 'QUARANTINED', 'DELETED'"
)
_MIMES = (
    "'image/jpeg', 'image/png', 'image/webp', 'application/pdf', "
    "'application/vnd.openxmlformats-officedocument.wordprocessingml.document'"
)


class MediaAsset(Base):
    __tablename__ = "media_assets"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_media_assets_workspace_id"),
        UniqueConstraint("private_s3_key", name="uq_media_assets_private_s3_key"),
        CheckConstraint("size_bytes > 0 AND size_bytes <= 20971520", name="ck_media_assets_size"),
        CheckConstraint(f"purpose IN ({_PURPOSES})", name="ck_media_assets_purpose"),
        CheckConstraint(f"status IN ({_STATUSES})", name="ck_media_assets_status"),
        CheckConstraint(f"declared_mime_type IN ({_MIMES})", name="ck_media_assets_declared_mime"),
        CheckConstraint("version >= 1", name="ck_media_assets_version"),
        Index(
            "ix_media_assets_ws_status",
            "workspace_id",
            text("created_at DESC"),
            text("id DESC"),
            postgresql_where=text("status = 'READY_PRIVATE'"),
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    uploaded_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    purpose: Mapped[str] = mapped_column(String(32))
    original_filename: Mapped[str] = mapped_column(String(255))
    declared_mime_type: Mapped[str] = mapped_column(String(80))
    verified_mime_type: Mapped[str | None] = mapped_column(String(80))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256_hex: Mapped[str | None] = mapped_column(CHAR(64))
    width_px: Mapped[int | None] = mapped_column(Integer)
    height_px: Mapped[int | None] = mapped_column(Integer)
    private_s3_key: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24), server_default=text("'PENDING_UPLOAD'"))
    rejection_reason: Mapped[str | None] = mapped_column(String(160))
    validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class PublishedMediaPin(Base):
    """Immutable pin seam. Publishing fills rows in M4."""

    __tablename__ = "published_media_pins"
    __table_args__ = (
        UniqueConstraint(
            "published_version_id",
            "media_asset_id",
            name="uq_published_media_pins_version_asset",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "media_asset_id"],
            ["media_assets.workspace_id", "media_assets.id"],
            name="fk_published_media_pins_asset",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "published_version_id"],
            ["published_versions.workspace_id", "published_versions.id"],
            name="fk_published_media_pins_version",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    published_version_id: Mapped[UUID] = mapped_column()
    media_asset_id: Mapped[UUID] = mapped_column()
    public_s3_key: Mapped[str] = mapped_column(Text)
    public_cdn_path: Mapped[str] = mapped_column(String(512))
    content_sha256: Mapped[str] = mapped_column(CHAR(64))
    pinned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
