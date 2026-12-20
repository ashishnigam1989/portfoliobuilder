"""Public template catalog routes. Responses are schema and tokens, not HTML."""

from fastapi import APIRouter, Query, Request

from app.modules.templates.application.service import TemplateCatalogService

router = APIRouter(prefix="/api/v1/templates", tags=["templates"])


def _catalog(request: Request) -> TemplateCatalogService:
    service: TemplateCatalogService = request.app.state.template_service
    return service


@router.get("", operation_id="templates_list_catalog")
async def list_templates(
    request: Request,
    template_kind: str | None = Query(default=None),
    persona_category: str | None = Query(default=None),
) -> dict[str, object]:
    return await _catalog(request).list_catalog(
        template_kind=template_kind,
        persona_category=persona_category,
    )


@router.get("/{template_slug_or_id}", operation_id="templates_get_detail")
async def get_template(template_slug_or_id: str, request: Request) -> dict[str, object]:
    return await _catalog(request).get_detail(template_slug_or_id)


@router.get(
    "/{template_slug_or_id}/versions",
    operation_id="templates_list_versions",
)
async def list_versions(template_slug_or_id: str, request: Request) -> dict[str, object]:
    return await _catalog(request).list_versions(template_slug_or_id)


@router.get(
    "/{template_slug_or_id}/versions/{semver}",
    operation_id="templates_get_version_schema",
)
async def get_version(template_slug_or_id: str, semver: str, request: Request) -> dict[str, object]:
    return await _catalog(request).get_version(template_slug_or_id, semver)
