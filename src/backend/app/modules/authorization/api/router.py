"""Effective permissions. Client role headers are ignored."""

from uuid import UUID

from fastapi import APIRouter, Request

from app.core.problems import Problem
from app.modules.authorization.domain.permissions import permissions_for_role

router = APIRouter(prefix="/api/v1", tags=["authorization"])


@router.get(
    "/workspaces/{workspace_id}/my-permissions", operation_id="authz_get_my_workspace_permissions"
)
async def my_permissions(workspace_id: UUID, request: Request) -> dict[str, object]:
    principal = getattr(request.state, "principal", None)
    if principal is None:
        raise Problem(
            401, "AUTH_SESSION_REQUIRED", "Authentication required", "Sign in to continue."
        )
    role = await request.app.state.workspace_service.active_role(principal.user_id, workspace_id)
    if role is None:
        raise Problem(404, "WORKSPACE_NOT_FOUND", "Workspace not found", "Workspace was not found.")
    return {
        "workspace_id": workspace_id,
        "role": role,
        "effective_permissions": sorted(permissions_for_role(role)),
    }
