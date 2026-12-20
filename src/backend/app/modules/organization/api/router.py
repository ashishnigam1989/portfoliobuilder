"""Organization routes that deny creation while OQ-B2B-04 is Open."""

from uuid import UUID

from fastapi import APIRouter, Request

from app.core.problems import Problem
from app.http.deps import require_csrf

router = APIRouter(prefix="/api/v1", tags=["organization"])


def _user(request: Request) -> object:
    principal = getattr(request.state, "principal", None)
    if principal is None:
        raise Problem(
            401, "AUTH_SESSION_REQUIRED", "Authentication required", "Sign in to continue."
        )
    return principal


@router.get("/organizations", operation_id="org_list_mine")
async def list_organizations(request: Request) -> dict[str, object]:
    _user(request)
    payload: dict[str, object] = await request.app.state.organization_service.list_mine()
    return payload


@router.post("/organizations", operation_id="org_create")
async def create_organization(request: Request) -> None:
    require_csrf(request)
    await request.app.state.organization_service.create()


@router.post("/organizations/{organization_id}/invitations", operation_id="org_create_invitation")
async def create_invitation(organization_id: UUID, request: Request) -> None:
    require_csrf(request)
    await request.app.state.organization_service.invite()
