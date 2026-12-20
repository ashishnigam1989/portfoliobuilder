"""Canonical profile HTTP routes for M2."""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from app.core.principal import Principal
from app.core.problems import Problem
from app.core.tokens import uuid7
from app.core.versions import required_version
from app.http.deps import require_csrf
from app.modules.profile.api.schemas import (
    AchievementCreate,
    AchievementPatch,
    CertificationCreate,
    CertificationPatch,
    CustomItemCreate,
    CustomItemPatch,
    CustomSectionCreate,
    CustomSectionPatch,
    EducationCreate,
    EducationPatch,
    ExperienceCreate,
    ExperiencePatch,
    HighlightCreate,
    HighlightPatch,
    ImportCommit,
    ImportCreate,
    ImportCurate,
    ProfilePatch,
    ProjectCreate,
    ProjectMediaBody,
    ProjectPatch,
    PublicationCreate,
    PublicationPatch,
    ReorderBody,
    ServiceCreate,
    ServicePatch,
    SkillCreate,
    SkillLinkBody,
    SkillPatch,
    SocialLinkCreate,
    SocialLinkPatch,
    TestimonialCreate,
    TestimonialPatch,
)
from app.modules.profile.application.commands import ProfileService

router = APIRouter(prefix="/api/v1", tags=["profile"])


def _profiles(request: Request) -> ProfileService:
    service: ProfileService = request.app.state.profile_service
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


def _etag(response: Response, version: object) -> None:
    response.headers["ETag"] = f'"v{version}"'


def _payload(body: BaseModel, *, unset: bool) -> dict[str, Any]:
    if unset:
        return body.model_dump(exclude_unset=True)
    return body.model_dump(exclude_none=True)


def _result(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise RuntimeError("expected object response")
    return {str(key): item for key, item in value.items()}


@router.get("/workspaces/{workspace_id}/profile", operation_id="profile_get_primary_aggregate")
async def get_profile(
    workspace_id: UUID, request: Request, response: Response
) -> dict[str, object]:
    principal = _user(request)
    body = await _profiles(request).get_aggregate(principal.user_id, workspace_id)
    profile = body["profile"]
    if isinstance(profile, dict):
        _etag(response, profile.get("version"))
    return body


@router.patch("/workspaces/{workspace_id}/profile", operation_id="profile_update_root")
async def patch_profile(
    workspace_id: UUID, body: ProfilePatch, request: Request, response: Response
) -> dict[str, object]:
    principal = require_csrf(request)
    data = _payload(body, unset=True)
    version = required_version(request.headers.get("if-match"), data.pop("version", None))
    updated = await _profiles(request).update_root(
        principal.user_id,
        workspace_id,
        data,
        version,
        _correlation(request),
    )
    _etag(response, updated.get("version"))
    return updated


@router.get("/workspaces/{workspace_id}/profiles", operation_id="profile_list_workspace_profiles")
async def list_profiles(workspace_id: UUID, request: Request) -> dict[str, object]:
    principal = _user(request)
    return await _profiles(request).list_profiles(principal.user_id, workspace_id)


@router.post(
    "/workspaces/{workspace_id}/profiles",
    operation_id="profile_create_additional",
    status_code=403,
)
async def create_profile(workspace_id: UUID, request: Request) -> None:
    principal = require_csrf(request)
    await _profiles(request).create_additional(principal.user_id, workspace_id)


@router.get(
    "/workspaces/{workspace_id}/profile/completeness",
    operation_id="profile_get_completeness",
)
async def get_completeness(workspace_id: UUID, request: Request) -> dict[str, object]:
    principal = _user(request)
    return await _profiles(request).get_completeness(principal.user_id, workspace_id)


def _mount(key: str, create_model: type[BaseModel], patch_model: type[BaseModel]) -> None:
    slug = key.replace("-", "_")

    @router.get(
        f"/workspaces/{{workspace_id}}/profile/{key}",
        operation_id=f"profile_list_{slug}",
    )
    async def list_items(workspace_id: UUID, request: Request) -> dict[str, object]:
        principal = _user(request)
        return await _profiles(request).list_items(
            principal.user_id, workspace_id, key
        )

    @router.post(
        f"/workspaces/{{workspace_id}}/profile/{key}",
        operation_id=f"profile_create_{slug}",
        status_code=201,
    )
    async def create_item(
        workspace_id: UUID,
        body: create_model,  # type: ignore[valid-type]
        request: Request,
    ) -> dict[str, object]:
        principal = require_csrf(request)
        data = _payload(body, unset=False)
        highlights = data.pop("highlights", None)
        skill_ids = data.pop("skill_ids", None)
        return await _profiles(request).create_item(
            principal.user_id,
            workspace_id,
            key,
            data,
            highlights=highlights,
            skill_ids=skill_ids,
        )

    @router.patch(
        f"/workspaces/{{workspace_id}}/profile/{key}/{{item_id}}",
        operation_id=f"profile_update_{slug}",
    )
    async def update_item(
        workspace_id: UUID,
        item_id: UUID,
        body: patch_model,  # type: ignore[valid-type]
        request: Request,
    ) -> dict[str, object]:
        principal = require_csrf(request)
        data = _payload(body, unset=True)
        version = required_version(request.headers.get("if-match"), data.pop("version", None))
        return await _profiles(request).update_item(
            principal.user_id, workspace_id, key, item_id, data, version
        )

    @router.delete(
        f"/workspaces/{{workspace_id}}/profile/{key}/{{item_id}}",
        operation_id=f"profile_delete_{slug}",
        status_code=204,
    )
    async def delete_item(workspace_id: UUID, item_id: UUID, request: Request) -> Response:
        principal = require_csrf(request)
        await _profiles(request).delete_item(
            principal.user_id, workspace_id, key, item_id
        )
        return Response(status_code=204)

    @router.put(
        f"/workspaces/{{workspace_id}}/profile/sections/{key}/reorder",
        operation_id=f"profile_reorder_{slug}",
    )
    async def reorder_items(
        workspace_id: UUID, body: ReorderBody, request: Request
    ) -> dict[str, object]:
        principal = require_csrf(request)
        return await _profiles(request).reorder(
            principal.user_id, workspace_id, key, body.ordered_ids
        )

    list_items.__name__ = f"list_{slug}"
    create_item.__name__ = f"create_{slug}"
    update_item.__name__ = f"update_{slug}"
    delete_item.__name__ = f"delete_{slug}"
    reorder_items.__name__ = f"reorder_{slug}"


_mount("experiences", ExperienceCreate, ExperiencePatch)
_mount("educations", EducationCreate, EducationPatch)
_mount("skills", SkillCreate, SkillPatch)
_mount("projects", ProjectCreate, ProjectPatch)
_mount("certifications", CertificationCreate, CertificationPatch)
_mount("publications", PublicationCreate, PublicationPatch)
_mount("achievements", AchievementCreate, AchievementPatch)
_mount("services", ServiceCreate, ServicePatch)
_mount("testimonials", TestimonialCreate, TestimonialPatch)
_mount("custom-sections", CustomSectionCreate, CustomSectionPatch)
_mount("social-links", SocialLinkCreate, SocialLinkPatch)


async def _create_child(
    request: Request,
    workspace_id: UUID,
    key: str,
    parent_id: UUID,
    body: BaseModel,
) -> dict[str, object]:
    principal = require_csrf(request)
    return await _profiles(request).create_item(
        principal.user_id,
        workspace_id,
        key,
        _payload(body, unset=False),
        parent_id=parent_id,
    )


async def _update_child(
    request: Request,
    workspace_id: UUID,
    key: str,
    parent_id: UUID,
    item_id: UUID,
    body: BaseModel,
) -> dict[str, object]:
    principal = require_csrf(request)
    data = _payload(body, unset=True)
    version = required_version(request.headers.get("if-match"), data.pop("version", None))
    return await _profiles(request).update_item(
        principal.user_id, workspace_id, key, item_id, data, version, parent_id=parent_id
    )


async def _delete_child(
    request: Request, workspace_id: UUID, key: str, parent_id: UUID, item_id: UUID
) -> Response:
    principal = require_csrf(request)
    await _profiles(request).delete_item(
        principal.user_id, workspace_id, key, item_id, parent_id=parent_id
    )
    return Response(status_code=204)


async def _reorder_child(
    request: Request, workspace_id: UUID, key: str, parent_id: UUID, body: ReorderBody
) -> dict[str, object]:
    principal = require_csrf(request)
    return await _profiles(request).reorder(
        principal.user_id, workspace_id, key, body.ordered_ids, parent_id=parent_id
    )


@router.post(
    "/workspaces/{workspace_id}/profile/experiences/{experience_id}/highlights",
    operation_id="profile_create_experience_highlight",
    status_code=201,
)
async def create_experience_highlight(
    workspace_id: UUID, experience_id: UUID, body: HighlightCreate, request: Request
) -> dict[str, object]:
    return await _create_child(request, workspace_id, "experience-highlights", experience_id, body)


@router.patch(
    "/workspaces/{workspace_id}/profile/experiences/{experience_id}/highlights/{item_id}",
    operation_id="profile_update_experience_highlight",
)
async def update_experience_highlight(
    workspace_id: UUID,
    experience_id: UUID,
    item_id: UUID,
    body: HighlightPatch,
    request: Request,
) -> dict[str, object]:
    return await _update_child(
        request, workspace_id, "experience-highlights", experience_id, item_id, body
    )


@router.delete(
    "/workspaces/{workspace_id}/profile/experiences/{experience_id}/highlights/{item_id}",
    operation_id="profile_delete_experience_highlight",
    status_code=204,
)
async def delete_experience_highlight(
    workspace_id: UUID, experience_id: UUID, item_id: UUID, request: Request
) -> Response:
    return await _delete_child(
        request, workspace_id, "experience-highlights", experience_id, item_id
    )


@router.put(
    "/workspaces/{workspace_id}/profile/experiences/{experience_id}/highlights/reorder",
    operation_id="profile_reorder_experience_highlights",
)
async def reorder_experience_highlights(
    workspace_id: UUID, experience_id: UUID, body: ReorderBody, request: Request
) -> dict[str, object]:
    return await _reorder_child(request, workspace_id, "experience-highlights", experience_id, body)


@router.put(
    "/workspaces/{workspace_id}/profile/experiences/{experience_id}/skills",
    operation_id="profile_replace_experience_skills",
)
async def replace_experience_skills(
    workspace_id: UUID, experience_id: UUID, body: SkillLinkBody, request: Request
) -> dict[str, object]:
    principal = require_csrf(request)
    return await _profiles(request).replace_skill_links(
        principal.user_id,
        workspace_id,
        owner_key="experiences",
        owner_id=experience_id,
        skill_ids=body.skill_ids,
    )


@router.post(
    "/workspaces/{workspace_id}/profile/projects/{project_id}/highlights",
    operation_id="profile_create_project_highlight",
    status_code=201,
)
async def create_project_highlight(
    workspace_id: UUID, project_id: UUID, body: HighlightCreate, request: Request
) -> dict[str, object]:
    return await _create_child(request, workspace_id, "project-highlights", project_id, body)


@router.patch(
    "/workspaces/{workspace_id}/profile/projects/{project_id}/highlights/{item_id}",
    operation_id="profile_update_project_highlight",
)
async def update_project_highlight(
    workspace_id: UUID, project_id: UUID, item_id: UUID, body: HighlightPatch, request: Request
) -> dict[str, object]:
    return await _update_child(
        request, workspace_id, "project-highlights", project_id, item_id, body
    )


@router.delete(
    "/workspaces/{workspace_id}/profile/projects/{project_id}/highlights/{item_id}",
    operation_id="profile_delete_project_highlight",
    status_code=204,
)
async def delete_project_highlight(
    workspace_id: UUID, project_id: UUID, item_id: UUID, request: Request
) -> Response:
    return await _delete_child(request, workspace_id, "project-highlights", project_id, item_id)


@router.put(
    "/workspaces/{workspace_id}/profile/projects/{project_id}/highlights/reorder",
    operation_id="profile_reorder_project_highlights",
)
async def reorder_project_highlights(
    workspace_id: UUID, project_id: UUID, body: ReorderBody, request: Request
) -> dict[str, object]:
    return await _reorder_child(request, workspace_id, "project-highlights", project_id, body)


@router.put(
    "/workspaces/{workspace_id}/profile/projects/{project_id}/skills",
    operation_id="profile_replace_project_skills",
)
async def replace_project_skills(
    workspace_id: UUID, project_id: UUID, body: SkillLinkBody, request: Request
) -> dict[str, object]:
    principal = require_csrf(request)
    return await _profiles(request).replace_skill_links(
        principal.user_id,
        workspace_id,
        owner_key="projects",
        owner_id=project_id,
        skill_ids=body.skill_ids,
    )


@router.put(
    "/workspaces/{workspace_id}/profile/projects/{project_id}/media",
    operation_id="profile_replace_project_media",
)
async def replace_project_media(
    workspace_id: UUID, project_id: UUID, body: ProjectMediaBody, request: Request
) -> dict[str, object]:
    principal = require_csrf(request)
    return await _profiles(request).replace_project_media(
        principal.user_id,
        workspace_id,
        project_id,
        [item.model_dump() for item in body.items],
    )


@router.post(
    "/workspaces/{workspace_id}/profile/custom-sections/{custom_section_id}/items",
    operation_id="profile_create_custom_item",
    status_code=201,
)
async def create_custom_item(
    workspace_id: UUID, custom_section_id: UUID, body: CustomItemCreate, request: Request
) -> dict[str, object]:
    return await _create_child(request, workspace_id, "custom-items", custom_section_id, body)


@router.patch(
    "/workspaces/{workspace_id}/profile/custom-sections/{custom_section_id}/items/{item_id}",
    operation_id="profile_update_custom_item",
)
async def update_custom_item(
    workspace_id: UUID,
    custom_section_id: UUID,
    item_id: UUID,
    body: CustomItemPatch,
    request: Request,
) -> dict[str, object]:
    return await _update_child(
        request, workspace_id, "custom-items", custom_section_id, item_id, body
    )


@router.delete(
    "/workspaces/{workspace_id}/profile/custom-sections/{custom_section_id}/items/{item_id}",
    operation_id="profile_delete_custom_item",
    status_code=204,
)
async def delete_custom_item(
    workspace_id: UUID, custom_section_id: UUID, item_id: UUID, request: Request
) -> Response:
    return await _delete_child(request, workspace_id, "custom-items", custom_section_id, item_id)


@router.put(
    "/workspaces/{workspace_id}/profile/custom-sections/{custom_section_id}/items/reorder",
    operation_id="profile_reorder_custom_items",
)
async def reorder_custom_items(
    workspace_id: UUID, custom_section_id: UUID, body: ReorderBody, request: Request
) -> dict[str, object]:
    return await _reorder_child(request, workspace_id, "custom-items", custom_section_id, body)


@router.post(
    "/workspaces/{workspace_id}/profile/imports",
    operation_id="profile_create_import",
    status_code=202,
)
async def create_import(
    workspace_id: UUID, body: ImportCreate, request: Request
) -> dict[str, object]:
    principal = require_csrf(request)
    return await _profiles(request).create_import(
        principal.user_id, workspace_id, body.source_media_id
    )


@router.get(
    "/workspaces/{workspace_id}/profile/imports/{staging_id}",
    operation_id="profile_get_import",
)
async def get_import(workspace_id: UUID, staging_id: UUID, request: Request) -> dict[str, object]:
    principal = _user(request)
    return await _profiles(request).get_import(
        principal.user_id, workspace_id, staging_id
    )


@router.patch(
    "/workspaces/{workspace_id}/profile/imports/{staging_id}",
    operation_id="profile_curate_import",
)
async def curate_import(
    workspace_id: UUID, staging_id: UUID, body: ImportCurate, request: Request
) -> dict[str, object]:
    principal = require_csrf(request)
    return await _profiles(request).curate_import(
        principal.user_id, workspace_id, staging_id, body.extracted_payload_jsonb
    )


@router.post(
    "/workspaces/{workspace_id}/profile/imports/{staging_id}/commit",
    operation_id="profile_commit_import",
)
async def commit_import(
    workspace_id: UUID, staging_id: UUID, body: ImportCommit, request: Request
) -> dict[str, object]:
    principal = require_csrf(request)
    raw = body.model_dump(exclude_none=True, by_alias=True)
    raw.pop("merge_strategy", None)
    sections = {key: value for key, value in raw.items() if isinstance(value, list)}
    return await _profiles(request).commit_import(
        principal.user_id, workspace_id, staging_id, sections, _correlation(request)
    )


@router.delete(
    "/workspaces/{workspace_id}/profile/imports/{staging_id}",
    operation_id="profile_discard_import",
    status_code=204,
)
async def discard_import(workspace_id: UUID, staging_id: UUID, request: Request) -> Response:
    principal = require_csrf(request)
    await _profiles(request).discard_import(
        principal.user_id, workspace_id, staging_id
    )
    return Response(status_code=204)
