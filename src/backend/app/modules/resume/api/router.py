"""Resume studio HTTP routes."""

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
from app.modules.resume.api.schemas import (
    CopyOverrideBody,
    ExportCreate,
    ItemsBody,
    ResumeCreate,
    ResumePatch,
    SectionsBody,
    SwitchLayoutBody,
    VersionCreate,
)
from app.modules.resume.application.service import ResumeService

router = APIRouter(prefix="/api/v1", tags=["resume"])


def _resumes(request: Request) -> ResumeService:
    service: ResumeService = request.app.state.resume_service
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
    resume = body.get("resume")
    if isinstance(resume, dict):
        response.headers["ETag"] = f'"v{resume.get("version")}"'


async def _idempotent_json(
    request: Request,
    *,
    scope: str,
    key: str,
    payload_hash: str,
    status: int,
    body: dict[str, object],
) -> JSONResponse:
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
    response = JSONResponse(status_code=status, content=encoded)
    _etag(response, encoded if isinstance(encoded, dict) else {})
    return response


@router.get("/workspaces/{workspace_id}/resumes", operation_id="resume_list")
async def list_resumes(workspace_id: UUID, request: Request) -> dict[str, object]:
    principal = _user(request)
    return await _resumes(request).list_resumes(principal.user_id, workspace_id)


@router.post("/workspaces/{workspace_id}/resumes", operation_id="resume_create", status_code=201)
async def create_resume(workspace_id: UUID, body: ResumeCreate, request: Request) -> JSONResponse:
    principal = require_csrf(request)
    key = require_idempotency_key(request.headers.get("idempotency-key"))
    payload_hash = sha256_hex(body.model_dump_json())
    scope = f"resume-create:{principal.user_id}:{workspace_id}"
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
    created = await _resumes(request).create(
        principal.user_id,
        workspace_id,
        title=body.title,
        target_role_title=body.target_role_title,
        template_version_id=body.template_version_id,
        correlation_id=_correlation(request),
    )
    return await _idempotent_json(
        request, scope=scope, key=key, payload_hash=payload_hash, status=201, body=created
    )


@router.get("/workspaces/{workspace_id}/resumes/{resume_id}", operation_id="resume_get")
async def get_resume(
    workspace_id: UUID, resume_id: UUID, request: Request, response: Response
) -> dict[str, object]:
    principal = _user(request)
    body = await _resumes(request).get(principal.user_id, workspace_id, resume_id)
    _etag(response, body)
    return body


@router.patch("/workspaces/{workspace_id}/resumes/{resume_id}", operation_id="resume_update")
async def update_resume(
    workspace_id: UUID,
    resume_id: UUID,
    body: ResumePatch,
    request: Request,
    response: Response,
) -> dict[str, object]:
    principal = require_csrf(request)
    data = body.model_dump(exclude_unset=True)
    version = required_version(request.headers.get("if-match"), data.pop("version", None))
    if body.formatting_tokens is not None:
        data["formatting_tokens"] = body.formatting_tokens.model_dump()
    updated = await _resumes(request).update(
        principal.user_id,
        workspace_id,
        resume_id,
        data,
        version,
        _correlation(request),
    )
    _etag(response, updated)
    return updated


@router.delete(
    "/workspaces/{workspace_id}/resumes/{resume_id}",
    operation_id="resume_delete",
    status_code=204,
)
async def delete_resume(workspace_id: UUID, resume_id: UUID, request: Request) -> Response:
    principal = require_csrf(request)
    await _resumes(request).delete(
        principal.user_id, workspace_id, resume_id, _correlation(request)
    )
    return Response(status_code=204)


@router.post(
    "/workspaces/{workspace_id}/resumes/{resume_id}/switch-layout",
    operation_id="resume_switch_layout",
)
async def switch_layout(
    workspace_id: UUID, resume_id: UUID, body: SwitchLayoutBody, request: Request
) -> dict[str, object]:
    principal = require_csrf(request)
    version = required_version(request.headers.get("if-match"), body.version)
    return await _resumes(request).switch_layout(
        principal.user_id,
        workspace_id,
        resume_id,
        version=version,
        target_template_id=body.target_template_id,
        correlation_id=_correlation(request),
    )


@router.put(
    "/workspaces/{workspace_id}/resumes/{resume_id}/sections",
    operation_id="resume_put_sections",
)
async def put_sections(
    workspace_id: UUID,
    resume_id: UUID,
    body: SectionsBody,
    request: Request,
    response: Response,
) -> dict[str, object]:
    principal = require_csrf(request)
    version = required_version(request.headers.get("if-match"), body.version)
    updated = await _resumes(request).put_sections(
        principal.user_id,
        workspace_id,
        resume_id,
        [item.model_dump() for item in body.sections],
        version,
        _correlation(request),
    )
    _etag(response, updated)
    return updated


@router.put(
    "/workspaces/{workspace_id}/resumes/{resume_id}/sections/{section_config_id}/items",
    operation_id="resume_put_section_items",
)
async def put_items(
    workspace_id: UUID,
    resume_id: UUID,
    section_config_id: UUID,
    body: ItemsBody,
    request: Request,
) -> dict[str, object]:
    principal = require_csrf(request)
    return await _resumes(request).put_items(
        principal.user_id,
        workspace_id,
        resume_id,
        section_config_id,
        [item.model_dump() for item in body.items],
    )


@router.get(
    "/workspaces/{workspace_id}/resumes/{resume_id}/copy-overrides",
    operation_id="resume_list_overrides",
)
async def list_overrides(
    workspace_id: UUID, resume_id: UUID, request: Request
) -> dict[str, object]:
    principal = _user(request)
    return await _resumes(request).list_overrides(principal.user_id, workspace_id, resume_id)


@router.put(
    "/workspaces/{workspace_id}/resumes/{resume_id}/copy-overrides",
    operation_id="resume_upsert_override",
)
async def upsert_override(
    workspace_id: UUID, resume_id: UUID, body: CopyOverrideBody, request: Request
) -> dict[str, object]:
    principal = require_csrf(request)
    return await _resumes(request).upsert_override(
        principal.user_id,
        workspace_id,
        resume_id,
        body.model_dump(),
        _correlation(request),
    )


@router.delete(
    "/workspaces/{workspace_id}/resumes/{resume_id}/copy-overrides/{override_id}",
    operation_id="resume_delete_override",
    status_code=204,
)
async def delete_override(
    workspace_id: UUID, resume_id: UUID, override_id: UUID, request: Request
) -> Response:
    principal = require_csrf(request)
    await _resumes(request).delete_override(principal.user_id, workspace_id, resume_id, override_id)
    return Response(status_code=204)


@router.post(
    "/workspaces/{workspace_id}/resumes/{resume_id}/copy-overrides/{override_id}/promote",
    operation_id="resume_promote_override_to_profile",
)
async def promote_override(
    workspace_id: UUID, resume_id: UUID, override_id: UUID, request: Request
) -> dict[str, object]:
    principal = require_csrf(request)
    version = required_version(request.headers.get("if-match"), None)
    return await _resumes(request).promote_override(
        principal.user_id,
        workspace_id,
        resume_id,
        override_id,
        version,
        _correlation(request),
    )


@router.get(
    "/workspaces/{workspace_id}/resumes/{resume_id}/preview",
    operation_id="resume_preview_draft",
)
async def preview_resume(
    workspace_id: UUID, resume_id: UUID, request: Request, response: Response
) -> dict[str, object]:
    principal = _user(request)
    body = await _resumes(request).preview(principal.user_id, workspace_id, resume_id)
    response.headers["Cache-Control"] = "private, no-store"
    return body


@router.post(
    "/workspaces/{workspace_id}/resumes/{resume_id}/versions",
    operation_id="resume_create_version",
    status_code=201,
)
async def create_version(
    workspace_id: UUID, resume_id: UUID, body: VersionCreate, request: Request
) -> JSONResponse:
    principal = require_csrf(request)
    key = require_idempotency_key(request.headers.get("idempotency-key"))
    payload_hash = sha256_hex(body.model_dump_json())
    scope = f"resume-version:{principal.user_id}:{resume_id}"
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
    created = await _resumes(request).create_version(
        principal.user_id,
        workspace_id,
        resume_id,
        version_label=body.version_label,
        export_formats=list(body.auto_enqueue_export_formats),
        correlation_id=_correlation(request),
    )
    return await _idempotent_json(
        request, scope=scope, key=key, payload_hash=payload_hash, status=201, body=created
    )


@router.get(
    "/workspaces/{workspace_id}/resumes/{resume_id}/versions",
    operation_id="resume_list_versions",
)
async def list_versions(workspace_id: UUID, resume_id: UUID, request: Request) -> dict[str, object]:
    principal = _user(request)
    return await _resumes(request).list_versions(principal.user_id, workspace_id, resume_id)


@router.get(
    "/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}",
    operation_id="resume_get_version",
)
async def get_version(
    workspace_id: UUID, resume_id: UUID, version_id: UUID, request: Request
) -> dict[str, object]:
    principal = _user(request)
    return await _resumes(request).get_version(
        principal.user_id, workspace_id, resume_id, version_id
    )


@router.post(
    "/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}/restore-to-draft",
    operation_id="resume_restore_version_to_draft",
)
async def restore_version(
    workspace_id: UUID,
    resume_id: UUID,
    version_id: UUID,
    request: Request,
    response: Response,
) -> dict[str, object]:
    principal = require_csrf(request)
    version = required_version(request.headers.get("if-match"), None)
    updated = await _resumes(request).restore(
        principal.user_id,
        workspace_id,
        resume_id,
        version_id,
        version,
        _correlation(request),
    )
    _etag(response, updated)
    return updated


@router.post(
    "/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}/exports",
    operation_id="resume_request_export",
)
async def request_export(
    workspace_id: UUID,
    resume_id: UUID,
    version_id: UUID,
    body: ExportCreate,
    request: Request,
) -> JSONResponse:
    principal = require_csrf(request)
    key = require_idempotency_key(request.headers.get("idempotency-key"))
    payload_hash = sha256_hex(body.model_dump_json())
    scope = f"resume-export:{principal.user_id}:{version_id}"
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
    status, created = await _resumes(request).request_export(
        principal.user_id,
        workspace_id,
        resume_id,
        version_id,
        body.export_format,
    )
    return await _idempotent_json(
        request, scope=scope, key=key, payload_hash=payload_hash, status=status, body=created
    )


@router.get(
    "/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}/exports/{export_id}",
    operation_id="resume_get_export_status",
)
async def export_status(
    workspace_id: UUID,
    resume_id: UUID,
    version_id: UUID,
    export_id: UUID,
    request: Request,
) -> dict[str, object]:
    principal = _user(request)
    return await _resumes(request).export_status(
        principal.user_id, workspace_id, resume_id, version_id, export_id
    )


@router.get(
    "/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}/exports/{export_id}/download",
    operation_id="resume_download_export",
)
async def download_export(
    workspace_id: UUID,
    resume_id: UUID,
    version_id: UUID,
    export_id: UUID,
    request: Request,
) -> dict[str, object]:
    principal = _user(request)
    return await _resumes(request).download_descriptor(
        principal.user_id, workspace_id, resume_id, version_id, export_id
    )


@router.get(
    "/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}/exports/{export_id}/content",
    operation_id="resume_read_signed_export",
)
async def read_signed_export(
    workspace_id: UUID,
    resume_id: UUID,
    version_id: UUID,
    export_id: UUID,
    exp: int,
    sig: str,
    request: Request,
) -> Response:
    payload = await _resumes(request).read_signed(
        workspace_id, resume_id, version_id, export_id, exp, sig
    )
    return Response(
        content=payload,
        media_type="application/pdf",
        headers={
            "Cache-Control": "private, max-age=60",
            "Content-Disposition": "attachment; filename=resume.pdf",
        },
    )
