"""AI suggestion HTTP routes. Approval is a separate request from generation."""

import json
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, StreamingResponse

from app.core.idempotency import finish_idempotent, require_idempotency_key, start_idempotent
from app.core.principal import Principal
from app.core.problems import Problem
from app.core.rate_limit import enforce_rate_limit
from app.core.tokens import sha256_hex, uuid7
from app.http.deps import require_csrf
from app.modules.ai.api.schemas import (
    DecisionBody,
    EditAndApproveBody,
    RejectBody,
    SuggestionCreate,
)
from app.modules.ai.application.service import AIService

router = APIRouter(prefix="/api/v1", tags=["ai"])


def _ai(request: Request) -> AIService:
    service: AIService = request.app.state.ai_service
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
    return JSONResponse(status_code=status, content=encoded)


@router.post(
    "/workspaces/{workspace_id}/ai/suggestions",
    operation_id="ai_create_suggestion",
    status_code=201,
)
async def create_suggestion(
    workspace_id: UUID, body: SuggestionCreate, request: Request
) -> JSONResponse:
    principal = require_csrf(request)
    await enforce_rate_limit(
        request.app.state.redis_cache,
        app_env=request.app.state.settings.app_env,
        bucket=f"ai:generate:{workspace_id}",
        limit=10,
        window_seconds=60,
    )
    key = require_idempotency_key(request.headers.get("idempotency-key"))
    payload_hash = sha256_hex(body.model_dump_json())
    scope = f"ai-suggest:{principal.user_id}:{workspace_id}"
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
    created = await _ai(request).create(
        principal.user_id,
        workspace_id,
        body.model_dump(),
        _correlation(request),
    )
    return await _idempotent(
        request, scope=scope, key=key, payload_hash=payload_hash, status=201, body=created
    )


@router.get(
    "/workspaces/{workspace_id}/ai/suggestions",
    operation_id="ai_list_suggestions",
)
async def list_suggestions(
    workspace_id: UUID,
    request: Request,
    status: str | None = Query(default="PENDING_REVIEW"),
) -> dict[str, object]:
    principal = _user(request)
    return await _ai(request).list_suggestions(principal.user_id, workspace_id, status=status)


@router.get(
    "/workspaces/{workspace_id}/ai/suggestions/{suggestion_id}",
    operation_id="ai_get_suggestion",
)
async def get_suggestion(
    workspace_id: UUID, suggestion_id: UUID, request: Request
) -> dict[str, object]:
    principal = _user(request)
    return await _ai(request).get(principal.user_id, workspace_id, suggestion_id)


@router.get(
    "/workspaces/{workspace_id}/ai/suggestions/{suggestion_id}/events",
    operation_id="ai_stream_suggestion_events",
)
async def stream_events(
    workspace_id: UUID, suggestion_id: UUID, request: Request
) -> StreamingResponse:
    principal = _user(request)
    suggestion = await _ai(request).get(principal.user_id, workspace_id, suggestion_id)

    async def events() -> AsyncIterator[str]:
        payload = json.dumps({"status": suggestion["status"]})
        yield f"event: stage\ndata: {payload}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


@router.post(
    "/workspaces/{workspace_id}/ai/suggestions/{suggestion_id}/approve",
    operation_id="ai_approve_suggestion",
)
async def approve_suggestion(
    workspace_id: UUID, suggestion_id: UUID, body: DecisionBody, request: Request
) -> JSONResponse:
    principal = require_csrf(request)
    key = require_idempotency_key(request.headers.get("idempotency-key"))
    payload_hash = sha256_hex(body.model_dump_json())
    scope = f"ai-approve:{principal.user_id}:{suggestion_id}"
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
    approved = await _ai(request).approve(
        principal.user_id,
        workspace_id,
        suggestion_id,
        suggestion_version=body.suggestion_version,
        target_expected_version=body.target_expected_version,
        correlation_id=_correlation(request),
    )
    return await _idempotent(
        request, scope=scope, key=key, payload_hash=payload_hash, status=200, body=approved
    )


@router.post(
    "/workspaces/{workspace_id}/ai/suggestions/{suggestion_id}/edit-and-approve",
    operation_id="ai_edit_and_approve_suggestion",
)
async def edit_and_approve(
    workspace_id: UUID, suggestion_id: UUID, body: EditAndApproveBody, request: Request
) -> JSONResponse:
    principal = require_csrf(request)
    key = require_idempotency_key(request.headers.get("idempotency-key"))
    payload_hash = sha256_hex(body.model_dump_json())
    scope = f"ai-edit-approve:{principal.user_id}:{suggestion_id}"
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
    saved = await _ai(request).edit_and_approve(
        principal.user_id,
        workspace_id,
        suggestion_id,
        suggestion_version=body.suggestion_version,
        target_expected_version=body.target_expected_version,
        edited_payload=body.edited_payload.model_dump(mode="json"),
        correlation_id=_correlation(request),
    )
    return await _idempotent(
        request, scope=scope, key=key, payload_hash=payload_hash, status=200, body=saved
    )


@router.post(
    "/workspaces/{workspace_id}/ai/suggestions/{suggestion_id}/reject",
    operation_id="ai_reject_suggestion",
)
async def reject_suggestion(
    workspace_id: UUID, suggestion_id: UUID, body: RejectBody, request: Request
) -> dict[str, object]:
    principal = require_csrf(request)
    return await _ai(request).reject(
        principal.user_id,
        workspace_id,
        suggestion_id,
        suggestion_version=body.suggestion_version,
        rejection_reason=body.rejection_reason,
    )


@router.get("/workspaces/{workspace_id}/ai/usage", operation_id="ai_get_usage_summary")
async def usage_summary(workspace_id: UUID, request: Request) -> dict[str, object]:
    principal = _user(request)
    return await _ai(request).usage(principal.user_id, workspace_id)


@router.get(
    "/workspaces/{workspace_id}/ai/usage/ledger",
    operation_id="ai_list_usage_ledger",
)
async def usage_ledger(workspace_id: UUID, request: Request) -> dict[str, object]:
    principal = _user(request)
    return await _ai(request).ledger(principal.user_id, workspace_id)
