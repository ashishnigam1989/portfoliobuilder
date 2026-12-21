"""Append-only audit writer. Query APIs arrive in M7."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.tokens import uuid7


class AuditLogWriter:
    async def append(
        self,
        session: AsyncSession,
        *,
        actor_user_id: UUID | None,
        actor_role: str | None,
        workspace_id: UUID | None,
        action_key: str,
        target_entity_type: str,
        target_entity_id: str,
        correlation_id: UUID,
        ip_prefix: str | None = None,
        metadata_json: str = '{"schema_version": 1}',
        actor_type: str = "USER",
        ticket_or_reason_code: str | None = None,
        organization_id: UUID | None = None,
    ) -> None:
        await session.execute(
            text(
                """
                INSERT INTO audit_logs (
                    id, actor_type, actor_user_id, actor_role, workspace_id,
                    organization_id, action_key, target_entity_type, target_entity_id,
                    ticket_or_reason_code, correlation_id, ip_prefix, metadata_jsonb
                ) VALUES (
                    :id, :actor_type, :actor_user_id, :actor_role, :workspace_id,
                    :organization_id, :action_key, :target_entity_type, :target_entity_id,
                    :ticket_or_reason_code, :correlation_id, :ip_prefix,
                    CAST(:metadata_json AS jsonb)
                )
                """
            ),
            {
                "id": uuid7(),
                "actor_type": actor_type,
                "actor_user_id": actor_user_id,
                "actor_role": actor_role,
                "workspace_id": workspace_id,
                "organization_id": organization_id,
                "action_key": action_key,
                "target_entity_type": target_entity_type,
                "target_entity_id": target_entity_id,
                "ticket_or_reason_code": ticket_or_reason_code,
                "correlation_id": correlation_id,
                "ip_prefix": ip_prefix,
                "metadata_json": metadata_json,
            },
        )
