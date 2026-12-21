"""Platform admin, public abuse reports, and read-only support diagnostics."""

from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from app.core.problems import Problem
from app.core.rate_limit import enforce_rate_limit
from app.core.tokens import sha256_hex, uuid7
from app.core.versions import required_version
from app.http.deps import client_ip_prefix, require_step_up
from app.modules.admin.api.schemas import (
    AbuseReportRequest,
    ModerationActionRequest,
    ReservedHandleCreate,
    TemplateCreateRequest,
    TemplateStatusRequest,
    TemplateVersionRequest,
)
from app.modules.admin.application.service import AdminService

router = APIRouter(prefix="/api/v1", tags=["admin"])


def _service(request: Request) -> AdminService:
    service = request.app.state.admin_service
    if not isinstance(service, AdminService):
        raise RuntimeError("admin service is not configured")
    return service


def _correlation(request: Request) -> UUID:
    raw = getattr(request.state, "request_id", None)
    try:
        return UUID(str(raw))
    except (TypeError, ValueError):
        return uuid7()


def _staff(request: Request) -> tuple[str, str]:
    """Step-up plus the ticket and reason headers required on staff routes."""

    require_step_up(request)
    ticket = request.headers.get("x-admin-ticket-id", "").strip()
    reason = request.headers.get("x-admin-reason-code", "").strip()
    if len(ticket) < 3 or len(ticket) > 120 or len(reason) < 3 or len(reason) > 64:
        raise Problem(
            400,
            "ADMIN_JUSTIFICATION_REQUIRED",
            "Admin justification required",
            "Send X-Admin-Ticket-Id and X-Admin-Reason-Code.",
        )
    return ticket, reason


@router.get("/admin/access-check", operation_id="admin_access_check", status_code=204)
async def access_check(request: Request) -> Response:
    principal = getattr(request.state, "principal", None)
    if principal is None:
        raise Problem(
            401, "AUTH_SESSION_REQUIRED", "Authentication required", "Sign in to continue."
        )
    await request.app.state.identity_service.assert_platform_admin(principal.user_id)
    return Response(status_code=204)


@router.post(
    "/public/abuse-reports",
    operation_id="admin_submit_public_abuse_report",
    status_code=202,
)
async def submit_abuse_report(body: AbuseReportRequest, request: Request) -> dict[str, str]:
    prefix = client_ip_prefix(request) or "unknown"
    await enforce_rate_limit(
        request.app.state.redis_cache,
        app_env=request.app.state.settings.app_env,
        bucket=f"public:abuse:{sha256_hex(prefix)[:32]}",
        limit=5,
        window_seconds=3600,
    )
    return await _service(request).submit_public_report(
        reported_url=body.reported_url,
        reason_category=body.reason_category,
        reporter_notes=body.reporter_notes,
    )


@router.get("/admin/moderation-cases", operation_id="admin_list_moderation_cases")
async def list_cases(
    request: Request,
    limit: int = Query(default=25, ge=1, le=100),
    cursor: str | None = None,
    status: str | None = None,
) -> dict[str, object]:
    _staff(request)
    principal = request.state.principal
    return await _service(request).list_cases(
        user_id=principal.user_id,
        limit=limit,
        cursor=cursor,
        status=status,
    )


@router.get(
    "/admin/moderation-cases/{case_id}",
    operation_id="admin_get_moderation_case",
)
async def get_case(case_id: UUID, request: Request) -> JSONResponse:
    _staff(request)
    body = await _service(request).get_case(
        user_id=request.state.principal.user_id, case_id=case_id
    )
    response = JSONResponse(content=jsonable_encoder(body))
    response.headers["ETag"] = f'"v{body["version"]}"'
    return response


@router.post(
    "/admin/moderation-cases/{case_id}/actions",
    operation_id="admin_action_moderation_case",
)
async def act_on_case(
    case_id: UUID, body: ModerationActionRequest, request: Request
) -> JSONResponse:
    ticket, reason = _staff(request)
    version = required_version(request.headers.get("if-match"), body.version)
    result = await _service(request).act_on_case(
        user_id=request.state.principal.user_id,
        case_id=case_id,
        action=body.action,
        justification=body.resolution_justification,
        expected_version=version,
        ticket_id=ticket,
        reason_code=reason,
        correlation_id=_correlation(request),
        ip_prefix=client_ip_prefix(request),
    )
    response = JSONResponse(content=jsonable_encoder(result))
    response.headers["ETag"] = f'"v{result["version"]}"'
    return response


@router.get("/admin/reserved-handles", operation_id="admin_list_reserved_handles")
async def list_handles(
    request: Request,
    limit: int = Query(default=25, ge=1, le=100),
    cursor: str | None = None,
) -> dict[str, object]:
    _staff(request)
    return await _service(request).list_handles(
        user_id=request.state.principal.user_id,
        limit=limit,
        cursor=cursor,
    )


@router.post(
    "/admin/reserved-handles",
    operation_id="admin_create_reserved_handle",
    status_code=201,
)
async def create_handle(body: ReservedHandleCreate, request: Request) -> dict[str, object]:
    ticket, reason = _staff(request)
    return await _service(request).create_handle(
        user_id=request.state.principal.user_id,
        handle=body.handle,
        reservation_scope=body.reservation_scope,
        category=body.category.strip(),
        reason=body.reason.strip(),
        ticket_id=ticket,
        reason_code=reason,
        correlation_id=_correlation(request),
        ip_prefix=client_ip_prefix(request),
    )


@router.delete(
    "/admin/reserved-handles/{handle}",
    operation_id="admin_delete_reserved_handle",
    status_code=204,
)
async def delete_handle(handle: str, request: Request) -> Response:
    ticket, reason = _staff(request)
    await _service(request).delete_handle(
        user_id=request.state.principal.user_id,
        handle=handle,
        ticket_id=ticket,
        reason_code=reason,
        correlation_id=_correlation(request),
        ip_prefix=client_ip_prefix(request),
    )
    return Response(status_code=204)


@router.get("/admin/templates", operation_id="admin_list_templates")
async def list_templates(request: Request) -> dict[str, object]:
    _staff(request)
    return await _service(request).list_templates(user_id=request.state.principal.user_id)


@router.post("/admin/templates", operation_id="admin_create_template", status_code=201)
async def create_template(body: TemplateCreateRequest, request: Request) -> dict[str, object]:
    ticket, reason = _staff(request)
    return await _service(request).create_template(
        user_id=request.state.principal.user_id,
        slug=body.slug,
        template_kind=body.template_kind,
        display_name=body.display_name,
        description=body.description,
        persona_category=body.persona_category,
        ticket_id=ticket,
        reason_code=reason,
        correlation_id=_correlation(request),
        ip_prefix=client_ip_prefix(request),
    )


@router.post(
    "/admin/templates/{template_id}/versions",
    operation_id="admin_publish_template_version",
    status_code=201,
)
async def publish_template_version(
    template_id: UUID, body: TemplateVersionRequest, request: Request
) -> dict[str, object]:
    ticket, reason = _staff(request)
    return await _service(request).publish_template_version(
        user_id=request.state.principal.user_id,
        template_id=template_id,
        semver=body.semver,
        source_template_version_id=body.source_template_version_id,
        ticket_id=ticket,
        reason_code=reason,
        correlation_id=_correlation(request),
        ip_prefix=client_ip_prefix(request),
    )


@router.patch("/admin/templates/{template_id}", operation_id="admin_update_template_status")
async def update_template_status(
    template_id: UUID, body: TemplateStatusRequest, request: Request
) -> JSONResponse:
    ticket, reason = _staff(request)
    version = required_version(request.headers.get("if-match"), body.version)
    updated = await _service(request).update_template_status(
        user_id=request.state.principal.user_id,
        template_id=template_id,
        status=body.status,
        expected_version=version,
        ticket_id=ticket,
        reason_code=reason,
        correlation_id=_correlation(request),
        ip_prefix=client_ip_prefix(request),
    )
    response = JSONResponse(content=jsonable_encoder(updated))
    response.headers["ETag"] = f'"v{updated["version"]}"'
    return response


@router.get(
    "/support/workspaces/{workspace_id}/diagnostics",
    operation_id="admin_support_get_workspace_diagnostics",
)
async def support_diagnostics(workspace_id: UUID, request: Request) -> dict[str, object]:
    ticket, reason = _staff(request)
    return await _service(request).support_diagnostics(
        user_id=request.state.principal.user_id,
        workspace_id=workspace_id,
        ticket_id=ticket,
        reason_code=reason,
        correlation_id=_correlation(request),
        ip_prefix=client_ip_prefix(request),
    )
