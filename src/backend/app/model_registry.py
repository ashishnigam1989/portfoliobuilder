"""Import ORM modules so Alembic and the app share one metadata registry."""

from app.modules.audit.infrastructure import orm as audit_orm
from app.modules.billing.infrastructure import orm as billing_orm
from app.modules.identity.infrastructure import orm as identity_orm
from app.modules.media.infrastructure import orm as media_orm
from app.modules.organization.infrastructure import orm as organization_orm
from app.modules.profile.infrastructure import orm as profile_orm
from app.modules.workspace.infrastructure import orm as workspace_orm

__all__ = [
    "audit_orm",
    "billing_orm",
    "identity_orm",
    "media_orm",
    "organization_orm",
    "profile_orm",
    "workspace_orm",
]
