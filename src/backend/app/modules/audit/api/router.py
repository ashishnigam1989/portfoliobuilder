"""Workspace audit query. Organization audit stays with the later org portal."""

from uuid import UUID

from fastapi import APIRouter, Query, Request

from app.http.deps import current_principal
from app.modules.audit.application.queries import AuditQueryService

router = APIRouter(prefix="/api/v1", tags=["audit"])


def _service(request: Request) -> AuditQueryService:
    service = request.app.state.audit_query_service
    if not isinstance(service, AuditQueryService):
        raise RuntimeError("audit query service is not configured")
    return service


@router.get(
    "/workspaces/{workspace_id}/audit-logs",
    operation_id="audit_list_workspace_logs",
)
async def list_workspace_logs(
    workspace_id: UUID,
    request: Request,
    limit: int = Query(default=25, ge=1, le=100),
    cursor: str | None = None,
) -> dict[str, object]:
    principal = current_principal(request)
    return await _service(request).list_workspace(
        user_id=principal.user_id,
        workspace_id=workspace_id,
        limit=limit,
        cursor=cursor,
    )
