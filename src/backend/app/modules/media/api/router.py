"""Media upload, quarantine, and private download routes."""

from uuid import UUID

from fastapi import APIRouter, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from app.core.idempotency import finish_idempotent, require_idempotency_key, start_idempotent
from app.core.principal import Principal
from app.core.problems import Problem
from app.core.tokens import sha256_hex
from app.http.deps import require_csrf
from app.modules.media.api.schemas import UploadIntentBody
from app.modules.media.application.service import MediaService

router = APIRouter(prefix="/api/v1", tags=["media"])


def _media(request: Request) -> MediaService:
    service: MediaService = request.app.state.media_service
    return service


def _user(request: Request) -> Principal:
    principal = getattr(request.state, "principal", None)
    if not isinstance(principal, Principal):
        raise Problem(
            401, "AUTH_SESSION_REQUIRED", "Authentication required", "Sign in to continue."
        )
    return principal


@router.post(
    "/workspaces/{workspace_id}/media/upload-intents",
    operation_id="media_create_upload_intent",
    status_code=201,
)
async def create_upload_intent(
    workspace_id: UUID, body: UploadIntentBody, request: Request
) -> JSONResponse:
    principal = require_csrf(request)
    key = require_idempotency_key(request.headers.get("idempotency-key"))
    payload_hash = sha256_hex(body.model_dump_json())
    scope = f"media-intent:{principal.user_id}:{workspace_id}"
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
    created = await _media(request).create_intent(
        principal.user_id,
        workspace_id,
        purpose=body.purpose,
        original_filename=body.original_filename,
        declared_mime_type=body.declared_mime_type,
        size_bytes=body.size_bytes,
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
    return JSONResponse(status_code=201, content=encoded)


@router.put(
    "/workspaces/{workspace_id}/media/{media_id}/local-bytes",
    operation_id="media_put_local_object",
    status_code=204,
)
async def put_local_object(workspace_id: UUID, media_id: UUID, request: Request) -> Response:
    principal = require_csrf(request)
    payload = await request.body()
    await _media(request).write_local(
        principal.user_id,
        workspace_id,
        media_id,
        payload=payload,
        content_type=request.headers.get("content-type", ""),
    )
    return Response(status_code=204)


@router.post(
    "/workspaces/{workspace_id}/media/{media_id}/complete",
    operation_id="media_complete_upload",
    status_code=202,
)
async def complete_upload(workspace_id: UUID, media_id: UUID, request: Request) -> JSONResponse:
    principal = require_csrf(request)
    body = await _media(request).complete(principal.user_id, workspace_id, media_id)
    return JSONResponse(status_code=202, content=jsonable_encoder(body))


@router.get("/workspaces/{workspace_id}/media", operation_id="media_list_assets")
async def list_assets(workspace_id: UUID, request: Request, limit: int = 25) -> dict[str, object]:
    principal = _user(request)
    return await _media(request).list_assets(
        principal.user_id, workspace_id, limit=limit
    )


@router.get("/workspaces/{workspace_id}/media/{media_id}", operation_id="media_get_asset")
async def get_asset(workspace_id: UUID, media_id: UUID, request: Request) -> dict[str, object]:
    principal = _user(request)
    return await _media(request).get_asset(
        principal.user_id, workspace_id, media_id
    )


@router.get(
    "/workspaces/{workspace_id}/media/{media_id}/download-url",
    operation_id="media_get_private_download_url",
)
async def download_url(workspace_id: UUID, media_id: UUID, request: Request) -> dict[str, object]:
    principal = _user(request)
    return await _media(request).download_url(
        principal.user_id, workspace_id, media_id
    )


@router.get(
    "/workspaces/{workspace_id}/media/{media_id}/content",
    operation_id="media_read_signed_content",
)
async def read_signed_content(
    workspace_id: UUID, media_id: UUID, exp: int, sig: str, request: Request
) -> Response:
    payload, mime = await _media(request).read_signed(
        workspace_id, media_id, exp, sig
    )
    return Response(
        content=payload,
        media_type=mime,
        headers={"Cache-Control": "private, max-age=60"},
    )


@router.delete(
    "/workspaces/{workspace_id}/media/{media_id}",
    operation_id="media_delete_asset",
    status_code=204,
)
async def delete_asset(workspace_id: UUID, media_id: UUID, request: Request) -> Response:
    principal = require_csrf(request)
    await _media(request).delete_asset(principal.user_id, workspace_id, media_id)
    return Response(status_code=204)
