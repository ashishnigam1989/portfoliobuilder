"""Public plan catalog. Checkout and webhooks are not mounted."""

from uuid import UUID

from fastapi import APIRouter, Request

from app.core.problems import Problem
from app.modules.billing.application.service import workspace_entitlement_body

router = APIRouter(prefix="/api/v1", tags=["billing"])


@router.get("/billing/plans", operation_id="billing_list_plans")
async def list_plans(request: Request, plan_scope: str | None = None) -> dict[str, object]:
    payload: dict[str, object] = await request.app.state.billing_service.list_plans(plan_scope)
    return payload


@router.get(
    "/workspaces/{workspace_id}/billing/entitlements",
    operation_id="billing_get_workspace_entitlements",
)
async def workspace_entitlements(workspace_id: UUID, request: Request) -> dict[str, object]:
    principal = getattr(request.state, "principal", None)
    if principal is None:
        raise Problem(
            401, "AUTH_SESSION_REQUIRED", "Authentication required", "Sign in to continue."
        )
    role = await request.app.state.workspace_service.active_role(principal.user_id, workspace_id)
    if role is None:
        raise Problem(404, "WORKSPACE_NOT_FOUND", "Workspace not found", "Workspace was not found.")
    rows = await request.app.state.billing_service.entitlements_for_scope("B2C_WORKSPACE")
    return workspace_entitlement_body(workspace_id, rows)
