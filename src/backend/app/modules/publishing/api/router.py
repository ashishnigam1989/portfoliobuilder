"""Publishing HTTP routes. Shared-link and custom-domain wizard routes stay unmounted."""

from collections.abc import Awaitable, Callable
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from app.core.idempotency import finish_idempotent, require_idempotency_key, start_idempotent
from app.core.principal import Principal
from app.core.problems import Problem
from app.core.tokens import sha256_hex, uuid7
from app.core.versions import required_version
from app.http.deps import require_csrf
from app.modules.publishing.api.schemas import (
    PublishBody,
    RollbackBody,
    SlugClaimBody,
    SlugModesBody,
    UnpublishBody,
)
from app.modules.publishing.application.service import PublishingService

router = APIRouter(prefix="/api/v1", tags=["publishing"])
internal_router = APIRouter(tags=["publishing-internal"])


def _service(request: Request) -> PublishingService:
    service: PublishingService = request.app.state.publishing_service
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


async def _idempotent(
    request: Request,
    *,
    scope: str,
    payload_hash: str,
    status: int,
    producer: Callable[[], Awaitable[dict[str, object]]],
) -> JSONResponse:
    key = require_idempotency_key(request.headers.get("idempotency-key"))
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
    body = await producer()
    encoded = jsonable_encoder(body)
    await finish_idempotent(
        request.app.state.redis_cache,
        app_env=request.app.state.settings.app_env,
        scope=scope,
        key=key,
        payload_hash=payload_hash,
        status=status,
        body=encoded,
    )
    return JSONResponse(status_code=status, content=encoded)


@router.get(
    "/workspaces/{workspace_id}/slugs/check",
    operation_id="publishing_check_slug_availability",
)
async def check_slug(
    workspace_id: UUID, request: Request, slug: str = Query(min_length=1, max_length=80)
) -> dict[str, object]:
    principal = _user(request)
    return await _service(request).check_slug(principal.user_id, workspace_id, slug)


@router.get("/workspaces/{workspace_id}/slugs", operation_id="publishing_list_workspace_slugs")
async def list_slugs(workspace_id: UUID, request: Request) -> dict[str, object]:
    principal = _user(request)
    return await _service(request).list_slugs(principal.user_id, workspace_id)


@router.post(
    "/workspaces/{workspace_id}/portfolios/{portfolio_id}/slug",
    operation_id="publishing_claim_or_rename_slug",
)
async def claim_slug(
    workspace_id: UUID, portfolio_id: UUID, body: SlugClaimBody, request: Request
) -> JSONResponse:
    principal = require_csrf(request)
    payload_hash = sha256_hex(body.model_dump_json())

    async def produce() -> dict[str, object]:
        return await _service(request).claim_slug(
            principal.user_id,
            workspace_id,
            portfolio_id,
            raw_slug=body.slug,
            enable_path_mode=body.enable_path_mode,
            enable_subdomain_mode=body.enable_subdomain_mode,
            correlation_id=_correlation(request),
        )

    response = await _idempotent(
        request,
        scope=f"slug-claim:{principal.user_id}:{portfolio_id}",
        payload_hash=payload_hash,
        status=200,
        producer=produce,
    )
    return response


@router.patch(
    "/workspaces/{workspace_id}/portfolios/{portfolio_id}/slug",
    operation_id="publishing_update_slug_modes",
)
async def update_slug_modes(
    workspace_id: UUID, portfolio_id: UUID, body: SlugModesBody, request: Request
) -> dict[str, object]:
    principal = require_csrf(request)
    version = required_version(request.headers.get("if-match"), body.version)
    return await _service(request).update_slug_modes(
        principal.user_id,
        workspace_id,
        portfolio_id,
        expected_version=version,
        enable_path_mode=body.enable_path_mode,
        enable_subdomain_mode=body.enable_subdomain_mode,
        correlation_id=_correlation(request),
    )


@router.delete(
    "/workspaces/{workspace_id}/portfolios/{portfolio_id}/slug",
    operation_id="publishing_release_slug",
    status_code=204,
)
async def release_slug(workspace_id: UUID, portfolio_id: UUID, request: Request) -> Response:
    principal = require_csrf(request)
    await _service(request).release_slug(
        principal.user_id, workspace_id, portfolio_id, _correlation(request)
    )
    return Response(status_code=204)


@router.post(
    "/workspaces/{workspace_id}/portfolios/{portfolio_id}/publish",
    operation_id="publishing_publish_portfolio",
    status_code=201,
)
async def publish_portfolio(
    workspace_id: UUID, portfolio_id: UUID, body: PublishBody, request: Request
) -> JSONResponse:
    principal = require_csrf(request)
    version = required_version(request.headers.get("if-match"), body.version)
    payload_hash = sha256_hex(body.model_dump_json())

    async def produce() -> dict[str, object]:
        return await _service(request).publish(
            principal.user_id,
            workspace_id,
            portfolio_id,
            email_verified=principal.email_verified,
            expected_version=version,
            release_note=body.release_note,
            correlation_id=_correlation(request),
        )

    return await _idempotent(
        request,
        scope=f"publish:{principal.user_id}:{portfolio_id}",
        payload_hash=payload_hash,
        status=201,
        producer=produce,
    )


@router.post(
    "/workspaces/{workspace_id}/portfolios/{portfolio_id}/unpublish",
    operation_id="publishing_unpublish_portfolio",
)
async def unpublish_portfolio(
    workspace_id: UUID, portfolio_id: UUID, body: UnpublishBody, request: Request
) -> dict[str, object]:
    principal = require_csrf(request)
    version = required_version(request.headers.get("if-match"), body.version)
    return await _service(request).unpublish(
        principal.user_id,
        workspace_id,
        portfolio_id,
        expected_version=version,
        correlation_id=_correlation(request),
    )


@router.get(
    "/workspaces/{workspace_id}/portfolios/{portfolio_id}/published-versions",
    operation_id="publishing_list_published_versions",
)
async def list_versions(
    workspace_id: UUID, portfolio_id: UUID, request: Request
) -> dict[str, object]:
    principal = _user(request)
    return await _service(request).list_versions(principal.user_id, workspace_id, portfolio_id)


@router.get(
    "/workspaces/{workspace_id}/portfolios/{portfolio_id}/published-versions/{version_number}",
    operation_id="publishing_get_published_version",
)
async def get_version(
    workspace_id: UUID, portfolio_id: UUID, version_number: int, request: Request
) -> dict[str, object]:
    principal = _user(request)
    return await _service(request).get_version(
        principal.user_id, workspace_id, portfolio_id, version_number
    )


@router.post(
    "/workspaces/{workspace_id}/portfolios/{portfolio_id}/rollback",
    operation_id="publishing_rollback_portfolio",
    status_code=201,
)
async def rollback_portfolio(
    workspace_id: UUID, portfolio_id: UUID, body: RollbackBody, request: Request
) -> JSONResponse:
    principal = require_csrf(request)
    version = required_version(request.headers.get("if-match"), body.version)
    payload_hash = sha256_hex(body.model_dump_json())

    async def produce() -> dict[str, object]:
        return await _service(request).rollback(
            principal.user_id,
            workspace_id,
            portfolio_id,
            email_verified=principal.email_verified,
            expected_version=version,
            source_version_number=body.source_version_number,
            correlation_id=_correlation(request),
        )

    return await _idempotent(
        request,
        scope=f"rollback:{principal.user_id}:{portfolio_id}",
        payload_hash=payload_hash,
        status=201,
        producer=produce,
    )


@router.get("/public/portfolios/resolve", operation_id="publishing_resolve_public_portfolio")
async def resolve_portfolio(
    request: Request,
    mode: str = Query(pattern="^(PATH|SUBDOMAIN|CUSTOM_DOMAIN)$"),
    slug: str | None = None,
    hostname: str | None = None,
) -> Response:
    status, body, headers = await _service(request).resolve(
        mode=mode,
        slug=slug,
        hostname=hostname,
        if_none_match=request.headers.get("if-none-match"),
    )
    if status == 304:
        response: Response = Response(status_code=304)
    else:
        response = JSONResponse(status_code=status, content=jsonable_encoder(body))
    for name, value in headers.items():
        response.headers[name] = value
    return response


@internal_router.get(
    "/internal/v1/domains/tls-allow",
    operation_id="internal_check_tier2_tls_allow",
)
async def tls_allow(
    request: Request, domain: str = Query(min_length=1, max_length=253)
) -> dict[str, object]:
    return await _service(request).tls_allow(
        domain, request.headers.get("x-internal-service-key", "")
    )
