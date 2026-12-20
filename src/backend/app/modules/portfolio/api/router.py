"""Draft portfolio HTTP routes. Publish routes live in the publishing module."""

from uuid import UUID

from fastapi import APIRouter, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from app.core.idempotency import finish_idempotent, require_idempotency_key, start_idempotent
from app.core.principal import Principal
from app.core.problems import Problem
from app.core.tokens import sha256_hex, uuid7
from app.core.versions import required_version
from app.http.deps import require_csrf
from app.modules.portfolio.api.schemas import (
    CopyOverrideBody,
    ItemsBody,
    PortfolioCreate,
    PortfolioPatch,
    SectionsBody,
    SwitchTemplateBody,
)
from app.modules.portfolio.application.service import PortfolioService

router = APIRouter(prefix="/api/v1", tags=["portfolio"])


def _portfolios(request: Request) -> PortfolioService:
    service: PortfolioService = request.app.state.portfolio_service
    return service


def _user(request: Request) -> Principal:
    principal = getattr(request.state, "principal", None)
    if not isinstance(principal, Principal):
        raise Problem(
            401, "AUTH_SESSION_REQUIRED", "Authentication required", "Sign in to continue."
        )
    return principal


def _correlation(request: Request) -> UUID:
    raw = getattr(request.state, "request_id", None)
    try:
        return UUID(str(raw))
    except (TypeError, ValueError):
        return uuid7()


def _etag(response: Response, body: dict[str, object]) -> None:
    portfolio = body.get("portfolio")
    if isinstance(portfolio, dict):
        response.headers["ETag"] = f'"v{portfolio.get("version")}"'


@router.get(
    "/workspaces/{workspace_id}/portfolios",
    operation_id="portfolio_list",
)
async def list_portfolios(workspace_id: UUID, request: Request) -> dict[str, object]:
    principal = _user(request)
    return await _portfolios(request).list_portfolios(principal.user_id, workspace_id)


@router.post(
    "/workspaces/{workspace_id}/portfolios",
    operation_id="portfolio_create",
    status_code=201,
)
async def create_portfolio(
    workspace_id: UUID, body: PortfolioCreate, request: Request
) -> JSONResponse:
    principal = require_csrf(request)
    key = require_idempotency_key(request.headers.get("idempotency-key"))
    payload_hash = sha256_hex(body.model_dump_json())
    scope = f"portfolio-create:{principal.user_id}:{workspace_id}"
    replay = await start_idempotent(
        request.app.state.redis_cache,
        app_env=request.app.state.settings.app_env,
        scope=scope,
        key=key,
        payload_hash=payload_hash,
    )
    if replay is not None:
        response = JSONResponse(status_code=int(replay["status"]), content=replay["body"])
        response.headers["Idempotency-Replayed"] = "true"
        return response
    created = await _portfolios(request).create(
        principal.user_id,
        workspace_id,
        title=body.title,
        template_version_id=body.template_version_id,
        correlation_id=_correlation(request),
    )
    encoded = jsonable_encoder(created)
    await finish_idempotent(
        request.app.state.redis_cache,
        app_env=request.app.state.settings.app_env,
        scope=scope,
        key=key,
        payload_hash=payload_hash,
        status=201,
        body=encoded,
    )
    response = JSONResponse(status_code=201, content=encoded)
    portfolio = encoded.get("portfolio")
    if isinstance(portfolio, dict):
        response.headers["ETag"] = f'"v{portfolio.get("version")}"'
    return response


@router.get(
    "/workspaces/{workspace_id}/portfolios/{portfolio_id}",
    operation_id="portfolio_get_draft",
)
async def get_portfolio(
    workspace_id: UUID, portfolio_id: UUID, request: Request, response: Response
) -> dict[str, object]:
    principal = _user(request)
    body = await _portfolios(request).get_draft(principal.user_id, workspace_id, portfolio_id)
    _etag(response, body)
    return body


@router.patch(
    "/workspaces/{workspace_id}/portfolios/{portfolio_id}",
    operation_id="portfolio_update_settings",
)
async def patch_portfolio(
    workspace_id: UUID,
    portfolio_id: UUID,
    body: PortfolioPatch,
    request: Request,
    response: Response,
) -> dict[str, object]:
    principal = require_csrf(request)
    data = body.model_dump(exclude_unset=True)
    version = required_version(request.headers.get("if-match"), data.pop("version", None))
    if isinstance(data.get("theme_tokens"), dict):
        data["theme_tokens"] = (
            body.theme_tokens.model_dump() if body.theme_tokens else data["theme_tokens"]
        )
    if isinstance(data.get("seo_settings"), dict) and body.seo_settings is not None:
        data["seo_settings"] = body.seo_settings.model_dump()
    updated = await _portfolios(request).update_settings(
        principal.user_id,
        workspace_id,
        portfolio_id,
        data,
        version,
        _correlation(request),
    )
    _etag(response, updated)
    return updated


@router.delete(
    "/workspaces/{workspace_id}/portfolios/{portfolio_id}",
    operation_id="portfolio_delete",
    status_code=204,
)
async def delete_portfolio(workspace_id: UUID, portfolio_id: UUID, request: Request) -> Response:
    principal = require_csrf(request)
    await _portfolios(request).delete(
        principal.user_id, workspace_id, portfolio_id, _correlation(request)
    )
    return Response(status_code=204)


@router.post(
    "/workspaces/{workspace_id}/portfolios/{portfolio_id}/switch-template",
    operation_id="portfolio_switch_template",
)
async def switch_template(
    workspace_id: UUID,
    portfolio_id: UUID,
    body: SwitchTemplateBody,
    request: Request,
) -> dict[str, object]:
    principal = require_csrf(request)
    data = body.model_dump()
    version = required_version(request.headers.get("if-match"), data.get("version"))
    return await _portfolios(request).switch_template(
        principal.user_id,
        workspace_id,
        portfolio_id,
        version=version,
        target_template_id=body.target_template_id,
        preserve_compatible_theme_tokens=body.preserve_compatible_theme_tokens,
        correlation_id=_correlation(request),
    )


@router.put(
    "/workspaces/{workspace_id}/portfolios/{portfolio_id}/sections",
    operation_id="portfolio_put_sections",
)
async def put_sections(
    workspace_id: UUID,
    portfolio_id: UUID,
    body: SectionsBody,
    request: Request,
    response: Response,
) -> dict[str, object]:
    principal = require_csrf(request)
    version = required_version(request.headers.get("if-match"), body.version)
    updated = await _portfolios(request).put_sections(
        principal.user_id,
        workspace_id,
        portfolio_id,
        [item.model_dump() for item in body.sections],
        version,
        _correlation(request),
    )
    _etag(response, updated)
    return updated


@router.put(
    "/workspaces/{workspace_id}/portfolios/{portfolio_id}/sections/{section_config_id}/items",
    operation_id="portfolio_put_section_items",
)
async def put_items(
    workspace_id: UUID,
    portfolio_id: UUID,
    section_config_id: UUID,
    body: ItemsBody,
    request: Request,
) -> dict[str, object]:
    principal = require_csrf(request)
    return await _portfolios(request).put_items(
        principal.user_id,
        workspace_id,
        portfolio_id,
        section_config_id,
        [item.model_dump() for item in body.items],
    )


@router.get(
    "/workspaces/{workspace_id}/portfolios/{portfolio_id}/copy-overrides",
    operation_id="portfolio_list_overrides",
)
async def list_overrides(
    workspace_id: UUID, portfolio_id: UUID, request: Request
) -> dict[str, object]:
    principal = _user(request)
    return await _portfolios(request).list_overrides(principal.user_id, workspace_id, portfolio_id)


@router.put(
    "/workspaces/{workspace_id}/portfolios/{portfolio_id}/copy-overrides",
    operation_id="portfolio_upsert_override",
)
async def upsert_override(
    workspace_id: UUID,
    portfolio_id: UUID,
    body: CopyOverrideBody,
    request: Request,
) -> dict[str, object]:
    principal = require_csrf(request)
    return await _portfolios(request).upsert_override(
        principal.user_id,
        workspace_id,
        portfolio_id,
        body.model_dump(),
        _correlation(request),
    )


@router.delete(
    "/workspaces/{workspace_id}/portfolios/{portfolio_id}/copy-overrides/{override_id}",
    operation_id="portfolio_delete_override",
    status_code=204,
)
async def delete_override(
    workspace_id: UUID, portfolio_id: UUID, override_id: UUID, request: Request
) -> Response:
    principal = require_csrf(request)
    await _portfolios(request).delete_override(
        principal.user_id, workspace_id, portfolio_id, override_id
    )
    return Response(status_code=204)


@router.post(
    "/workspaces/{workspace_id}/portfolios/{portfolio_id}/copy-overrides/{override_id}/promote",
    operation_id="portfolio_promote_override_to_profile",
)
async def promote_override(
    workspace_id: UUID,
    portfolio_id: UUID,
    override_id: UUID,
    request: Request,
) -> dict[str, object]:
    principal = require_csrf(request)
    version = required_version(request.headers.get("if-match"), None)
    return await _portfolios(request).promote_override(
        principal.user_id,
        workspace_id,
        portfolio_id,
        override_id,
        version,
        _correlation(request),
    )
