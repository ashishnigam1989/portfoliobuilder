"""Application facade. Sibling modules import this layer, not ORM models."""

from app.modules.identity.application.service import purge_expired_auth_rows

__all__ = ["purge_expired_auth_rows"]
