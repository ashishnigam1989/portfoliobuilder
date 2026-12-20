"""Workspace HTTP routes for M1."""

from uuid import UUID

from fastapi import APIRouter, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import Field

from app.core.idempotency import finish_idempotent, require_idempotency_key, start_idempotent
from app.core.principal import Principal
from app.core.problems import Problem
from app.core.schemas import StrictRequestModel
from app.core.tokens import sha256_hex, uuid7
from app.core.versions import required_version
from app.http.deps import require_csrf, require_step_up

router = APIRouter(prefix="/api/v1", tags=["workspace"])


class WorkspaceSettingsBody(StrictRequestModel):
    schema_version: int = 1


class UpdateWorkspaceBody(StrictRequestModel):
    display_name: str = Field(min_length=1, max_length=120)
    settings_jsonb: WorkspaceSettingsBody
    version: int | None = None


class DeletionBody(StrictRequestModel):
    confirmation_slug: str = Field(min_length=1, max_length=63)
    reason: str = Field(min_length=1, max_length=200)


class InvitationBody(StrictRequestModel):
    invitee_email: str = Field(min_length=3, max_length=320)
    role: str = Field(min_length=1, max_length=24)


def _correlation(request: Request) -> UUID:
    raw = getattr(request.state, "request_id", None)
    try:
        return UUID(str(raw))
    except (TypeError, ValueError):
        return uuid7()


def _require_user(request: Request) -> Principal:
    principal = getattr(request.state, "principal", None)
    if not isinstance(principal, Principal):
        raise Problem(
            401, "AUTH_SESSION_REQUIRED", "Authentication required", "Sign in to continue."
        )
    return principal


def _view(item: object) -> dict[str, object]:
    return {
        "id": item.id,  # type: ignore[attr-defined]
        "slug": item.slug,  # type: ignore[attr-defined]
        "display_name": item.display_name,  # type: ignore[attr-defined]
        "workspace_kind": item.workspace_kind,  # type: ignore[attr-defined]
        "status": item.status,  # type: ignore[attr-defined]
        "settings_jsonb": item.settings_jsonb,  # type: ignore[attr-defined]
        "version": item.version,  # type: ignore[attr-defined]
        "role": item.role,  # type: ignore[attr-defined]
        "primary_profile_id": item.primary_profile_id,  # type: ignore[attr-defined]
    }


@router.get("/workspaces", operation_id="workspace_list_mine")
async def list_workspaces(request: Request) -> dict[str, object]:
    principal = _require_user(request)
    items = await request.app.state.workspace_service.list_for_user(principal.user_id)
    return {
        "items": [_view(item) for item in items],
        "page_info": {"limit": 25, "has_next_page": False, "next_cursor": None},
    }


@router.post("/workspaces", operation_id="workspace_create", status_code=403)
async def create_workspace(request: Request) -> None:
    principal = require_csrf(request)
    await request.app.state.workspace_service.create_additional(
        principal.user_id, "Additional workspace"
    )


@router.post("/workspaces/invitations/accept", operation_id="workspace_accept_invitation")
async def accept_invitation(request: Request) -> None:
    require_csrf(request)
    raise Problem(
        403,
        "INSUFFICIENT_ROLE_PERMISSION",
        "Invitations are not enabled",
        "Workspace invitations are not enabled.",
        meta={"required_permission": "workspace:manage_members", "open_question": "OQ-WS-04"},
    )


@router.get("/workspaces/{workspace_id}", operation_id="workspace_get")
async def get_workspace(workspace_id: UUID, request: Request) -> dict[str, object]:
    principal = _require_user(request)
    view = await request.app.state.workspace_service.get(principal.user_id, workspace_id)
    return _view(view)


@router.patch("/workspaces/{workspace_id}", operation_id="workspace_update")
async def update_workspace(
    workspace_id: UUID, body: UpdateWorkspaceBody, request: Request
) -> dict[str, object]:
    principal = require_csrf(request)
    version = required_version(request.headers.get("if-match"), body.version)
    if body.settings_jsonb.schema_version != 1:
        raise Problem(
            422, "VALIDATION_ERROR", "Validation failed", "settings_jsonb.schema_version must be 1."
        )
    view = await request.app.state.workspace_service.update(
        principal.user_id,
        workspace_id,
        display_name=body.display_name,
        settings_jsonb=body.settings_jsonb.model_dump(),
        version=version,
        correlation_id=_correlation(request),
    )
    return _view(view)


@router.post("/workspaces/{workspace_id}/invitations", operation_id="workspace_create_invitation")
async def create_invitation(workspace_id: UUID, body: InvitationBody, request: Request) -> None:
    principal = require_csrf(request)
    await request.app.state.workspace_service.deny_invitation(principal.user_id, workspace_id)


@router.post(
    "/workspaces/{workspace_id}/exports", operation_id="workspace_request_export", status_code=202
)
async def request_export(workspace_id: UUID, request: Request) -> JSONResponse:
    principal = require_step_up(request)
    key = require_idempotency_key(request.headers.get("idempotency-key"))
    payload_hash = sha256_hex(str(workspace_id))
    scope = f"export:{principal.user_id}:{workspace_id}"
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
    payload = await request.app.state.workspace_service.request_export(
        principal.user_id,
        workspace_id,
        correlation_id=_correlation(request),
    )
    encoded = jsonable_encoder(payload)
    await finish_idempotent(
        request.app.state.redis_cache,
        app_env=request.app.state.settings.app_env,
        scope=scope,
        key=key,
        payload_hash=payload_hash,
        status=202,
        body=encoded,
    )
    return JSONResponse(status_code=202, content=encoded)


@router.get(
    "/workspaces/{workspace_id}/exports/{export_id}/download",
    operation_id="workspace_download_export",
)
async def download_export(workspace_id: UUID, export_id: UUID, request: Request) -> Response:
    principal = _require_user(request)
    body = await request.app.state.workspace_service.read_export(
        principal.user_id, workspace_id, export_id
    )
    return Response(content=body, media_type="application/json")


@router.post(
    "/workspaces/{workspace_id}/deletion-requests",
    operation_id="workspace_request_deletion",
    status_code=202,
)
async def request_deletion(
    workspace_id: UUID, body: DeletionBody, request: Request
) -> JSONResponse:
    principal = require_step_up(request)
    key = require_idempotency_key(request.headers.get("idempotency-key"))
    payload_hash = sha256_hex(body.model_dump_json())
    scope = f"workspace-delete:{principal.user_id}:{workspace_id}"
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
    payload = await request.app.state.workspace_service.request_deletion(
        principal.user_id,
        workspace_id,
        confirmation_slug=body.confirmation_slug,
        reason=body.reason,
        correlation_id=_correlation(request),
    )
    encoded = jsonable_encoder(payload)
    await finish_idempotent(
        request.app.state.redis_cache,
        app_env=request.app.state.settings.app_env,
        scope=scope,
        key=key,
        payload_hash=payload_hash,
        status=202,
        body=encoded,
    )
    return JSONResponse(status_code=202, content=encoded)


@router.post(
    "/workspaces/{workspace_id}/deletion-requests/cancel", operation_id="workspace_cancel_deletion"
)
async def cancel_deletion(workspace_id: UUID, request: Request) -> dict[str, str]:
    principal = require_csrf(request)
    return await request.app.state.workspace_service.cancel_deletion(  # type: ignore[no-any-return]
        principal.user_id,
        workspace_id,
        _correlation(request),
    )
