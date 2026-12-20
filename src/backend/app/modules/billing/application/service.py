"""Plan catalog and entitlement reads. Checkout stays unmounted (M8)."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.billing.domain.entitlements import entitlement_allows


class BillingQueryService:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def list_plans(self, plan_scope: str | None) -> dict[str, object]:
        clause = ""
        params: dict[str, object] = {}
        if plan_scope:
            clause = "WHERE plans.plan_scope = :plan_scope"
            params["plan_scope"] = plan_scope
        async with self._session_factory() as session, session.begin():
            plans = (
                (
                    await session.execute(
                        text(
                            f"""
                        SELECT id, plan_code, plan_scope, display_name,
                               is_active, is_default_fallback
                        FROM billing_plans AS plans
                        {clause}
                        ORDER BY plan_code
                        """
                        ),
                        params,
                    )
                )
                .mappings()
                .all()
            )
            items = []
            for plan in plans:
                entitlements = (
                    (
                        await session.execute(
                            text(
                                """
                            SELECT capability_key, limit_type, boolean_value, integer_value
                            FROM plan_entitlements
                            WHERE plan_id = :plan_id
                            ORDER BY capability_key
                            """
                            ),
                            {"plan_id": plan["id"]},
                        )
                    )
                    .mappings()
                    .all()
                )
                items.append(
                    {
                        "plan_code": plan["plan_code"],
                        "plan_scope": plan["plan_scope"],
                        "display_name": plan["display_name"],
                        "is_active": plan["is_active"],
                        "is_default_fallback": plan["is_default_fallback"],
                        "entitlements": [dict(row) for row in entitlements],
                    }
                )
        return {"items": items}

    async def entitlements_for_scope(self, plan_scope: str) -> list[dict[str, object]]:
        payload = await self.list_plans(plan_scope)
        items = payload["items"]
        if not isinstance(items, list) or not items:
            return []
        first = items[0]
        entitlements = first["entitlements"] if isinstance(first, dict) else []
        return entitlements if isinstance(entitlements, list) else []

    async def check(self, capability_key: str, used: int = 0) -> bool:
        rows = await self.entitlements_for_scope("B2C_WORKSPACE")
        for row in rows:
            if row.get("capability_key") == capability_key:
                integer_value = row.get("integer_value")
                boolean_value = row.get("boolean_value")
                return entitlement_allows(
                    str(row.get("limit_type")),
                    boolean_value=boolean_value if isinstance(boolean_value, bool) else None,
                    integer_value=integer_value if isinstance(integer_value, int) else None,
                    used=used,
                )
        return False


def workspace_entitlement_body(
    workspace_id: UUID, rows: list[dict[str, object]]
) -> dict[str, object]:
    return {
        "workspace_id": workspace_id,
        "plan_code": "DEFAULT_LAUNCH_B2C",
        "entitlements": rows,
    }
