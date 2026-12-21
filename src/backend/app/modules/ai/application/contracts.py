"""Ports the AI module uses. Wiring supplies the implementations."""

from typing import Protocol
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.domain.gateway import LLMTaskRequest, LLMTaskResponse


class AIGatewayPort(Protocol):
    async def complete(self, request: LLMTaskRequest) -> LLMTaskResponse: ...


class CareerTextPort(Protocol):
    async def read(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        target: dict[str, object],
    ) -> dict[str, object]: ...

    async def apply(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        target: dict[str, object],
        payload: dict[str, object],
        expected_version: int,
    ) -> int: ...
