"""Organization facade. Product creation stays closed while OQ-B2B-04 is Open."""

from app.core.config import Settings
from app.core.problems import Problem


class OrganizationService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def list_mine(self) -> dict[str, object]:
        return {
            "items": [],
            "page_info": {"limit": 25, "has_next_page": False, "next_cursor": None},
        }

    async def create(self) -> None:
        if not self._settings.organization_portal_enabled:
            raise _denied()
        raise _denied()

    async def invite(self) -> None:
        if not self._settings.organization_portal_enabled:
            raise _denied()
        raise _denied()


def _denied() -> Problem:
    return Problem(
        403,
        "INSUFFICIENT_ROLE_PERMISSION",
        "Organizations are not enabled",
        "Organization creation and invites are not enabled.",
        meta={"required_permission": "org:manage", "open_question": "OQ-B2B-04"},
    )
