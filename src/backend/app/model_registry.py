"""Import ORM modules so Alembic and the app share one metadata registry."""

from app.modules.admin.infrastructure import orm as admin_orm
from app.modules.ai.infrastructure import orm as ai_orm
from app.modules.audit.infrastructure import orm as audit_orm
from app.modules.billing.infrastructure import orm as billing_orm
from app.modules.cms.infrastructure import orm as cms_orm
from app.modules.identity.infrastructure import orm as identity_orm
from app.modules.media.infrastructure import orm as media_orm
from app.modules.organization.infrastructure import orm as organization_orm
from app.modules.portfolio.infrastructure import orm as portfolio_orm
from app.modules.profile.infrastructure import orm as profile_orm
from app.modules.publishing.infrastructure import orm as publishing_orm
from app.modules.resume.infrastructure import orm as resume_orm
from app.modules.templates.infrastructure import orm as templates_orm
from app.modules.workspace.infrastructure import orm as workspace_orm

__all__ = [
    "admin_orm",
    "ai_orm",
    "audit_orm",
    "billing_orm",
    "cms_orm",
    "identity_orm",
    "media_orm",
    "organization_orm",
    "portfolio_orm",
    "profile_orm",
    "publishing_orm",
    "resume_orm",
    "templates_orm",
    "workspace_orm",
]
