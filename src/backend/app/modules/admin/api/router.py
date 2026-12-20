"""Platform-admin denial probe for M1. Moderation screens arrive in M7."""

from fastapi import APIRouter, Request, Response

from app.core.problems import Problem

router = APIRouter(prefix="/api/v1", tags=["admin"])


@router.get("/admin/access-check", operation_id="admin_access_check", status_code=204)
async def access_check(request: Request) -> Response:
    principal = getattr(request.state, "principal", None)
    if principal is None:
        raise Problem(
            401, "AUTH_SESSION_REQUIRED", "Authentication required", "Sign in to continue."
        )
    await request.app.state.identity_service.assert_platform_admin(principal.user_id)
    return Response(status_code=204)
