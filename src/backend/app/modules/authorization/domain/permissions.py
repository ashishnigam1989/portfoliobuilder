"""Server-side permission keys for the owner role (DOC-P5-02 Sec. 2).

``workspace:manage_members`` and ``review:comment`` stay absent while
``OQ-WS-04`` is Open. Client-supplied role names are never read here.
"""

OWNER_PERMISSIONS = frozenset(
    {
        "workspace:read",
        "workspace:manage_settings",
        "workspace:export_data",
        "workspace:delete",
        "profile:read",
        "profile:write",
        "portfolio:read_draft",
        "portfolio:write_draft",
        "portfolio:publish",
        "domain:manage",
        "resume:read",
        "resume:write",
        "ai:generate",
        "ai:decide",
        "media:read",
        "media:write",
        "billing:manage_workspace",
        "audit:read_workspace",
    }
)


def permissions_for_role(role: str) -> frozenset[str]:
    if role == "WS_OWNER":
        return OWNER_PERMISSIONS
    return frozenset()
