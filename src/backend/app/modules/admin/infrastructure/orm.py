"""Reserved handles. The admin screen that edits them arrives in M7."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, String, text
from sqlalchemy.orm import Mapped, mapped_column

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
