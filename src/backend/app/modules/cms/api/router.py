"""Dashboard and draft preview. Review-comment writes stay denied."""

from uuid import UUID

from fastapi import APIRouter, Request, Response

from app.core.principal import Principal
from app.core.problems import Problem
from app.http.deps import require_csrf
from app.modules.cms.application.service import CmsService

router = APIRouter(prefix="/api/v1", tags=["cms"])


def _cms(request: Request) -> CmsService:
    service: CmsService = request.app.state.cms_service
    return service


def _user(request: Request) -> Principal:
    principal = getattr(request.state, "principal", None)
    if not isinstance(principal, Principal):
        raise Problem(
            401, "AUTH_SESSION_REQUIRED", "Authentication required", "Sign in to continue."
        )
    return principal


@router.get(
    "/workspaces/{workspace_id}/dashboard",
    operation_id="cms_get_workspace_dashboard",
)
async def dashboard(workspace_id: UUID, request: Request) -> dict[str, object]:
    principal = _user(request)
    return await _cms(request).dashboard(principal.user_id, workspace_id)


@router.get(
    "/workspaces/{workspace_id}/portfolios/{portfolio_id}/preview",
    operation_id="cms_preview_portfolio_draft",
)
async def preview(
    workspace_id: UUID, portfolio_id: UUID, request: Request, response: Response
) -> dict[str, object]:
    principal = _user(request)
    body = await _cms(request).preview(principal.user_id, workspace_id, portfolio_id)
    response.headers["Cache-Control"] = "private, no-store"
    return body


@router.get(
    "/workspaces/{workspace_id}/review-comments",
    operation_id="cms_list_review_comments",
)
async def list_comments(workspace_id: UUID, request: Request) -> dict[str, object]:
    principal = _user(request)
    return await _cms(request).list_comments(principal.user_id, workspace_id)


@router.post(
    "/workspaces/{workspace_id}/review-comments",
    operation_id="cms_create_review_comment",
    status_code=403,
)
async def create_comment(workspace_id: UUID, request: Request) -> None:
    require_csrf(request)
    _user(request)
    _ = workspace_id
    _cms(request).deny_comment_write()
