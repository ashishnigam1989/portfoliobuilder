"""Shared column helpers for module ORM mappings."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, Integer, text
from sqlalchemy.orm import Mapped, mapped_column


def uuid_pk() -> Mapped[UUID]:
    return mapped_column(primary_key=True, server_default=text("pb_uuid_v7()"))


def version_column() -> Mapped[int]:
    return mapped_column(Integer, nullable=False, server_default=text("1"))


def created_at_column() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))


def updated_at_column() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))
