"""Suggestion lifecycle. Create never writes the target field."""

import json
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID

from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.problems import Problem
from app.core.rls import apply_tenant
from app.core.tokens import uuid7
from app.modules.ai.application.contracts import AIGatewayPort, CareerTextPort
from app.modules.ai.domain.capabilities import (
    CAPABILITY_TARGET,
    DISABLED_UNTIL_DECIDED,
    PROMPT_VERSION,
    SYSTEM_TEMPLATE,
)
from app.modules.ai.domain.fabrication import source_is_sufficient, validate_grounding
from app.modules.ai.domain.gateway import LLMTaskRequest, LLMTaskResponse, ProviderUnavailable
from app.modules.audit.application.service import AuditLogWriter


class RoleLookup(Protocol):
    async def active_role(self, user_id: UUID, workspace_id: UUID) -> str | None: ...


class PermissionCheck(Protocol):
    def __call__(self, role: str | None, permission: str) -> bool: ...


class EntitlementPort(Protocol):
    async def check(self, capability_key: str, used: int = 0) -> bool: ...


class AIService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        settings: Settings,
        roles: RoleLookup,
        allows: PermissionCheck,
        entitlements: EntitlementPort,
        texts: CareerTextPort,
        audit: AuditLogWriter,
        redis: Redis,
        gateway: AIGatewayPort,
    ) -> None:
        self._session_factory = session_factory
        self._settings = settings
        self._roles = roles
        self._allows = allows
        self._entitlements = entitlements
        self._texts = texts
        self._audit = audit
        self._redis = redis
        self._gateway = gateway

    def bind_gateway(self, gateway: AIGatewayPort) -> None:
        self._gateway = gateway

    async def create(
        self,
        user_id: UUID,
        workspace_id: UUID,
        body: dict[str, object],
        correlation_id: UUID,
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "ai:generate")
        capability = str(body["capability_key"])
        self._require_capability(
            capability, str(body["target_entity_type"]), str(body["target_field_key"])
        )
        target = _target(body)
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            await self._require_allowance(session, workspace_id)
            source = await self._texts.read(session, workspace_id, target)
        source_text = str(source["text"])
        if not source_is_sufficient(source_text):
            raise Problem(
                422,
                "AI_INSUFFICIENT_SOURCE_FACTS",
                "Not enough source facts",
                "Add at least 15 characters of your own notes before requesting a suggestion.",
            )
        facts = _grounded_facts(body, source)
        template_id = await self._template_id(user_id, workspace_id, capability)
        generated = await self._generate(capability, facts, source)
        passed, report, suggested, coaching, response = generated
        suggestion_id = uuid7()
        status = "PENDING_REVIEW" if passed else "FAILED"
        expires_at = datetime.now(UTC) + timedelta(days=self._settings.ai_suggestion_ttl_days)
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            if passed:
                await self._supersede(session, workspace_id, target, suggestion_id)
            await session.execute(
                text(
                    """
                    INSERT INTO ai_suggestions (
                        id, workspace_id, requested_by_user_id, capability_key,
                        prompt_template_id, target_domain, target_parent_id,
                        target_entity_type, target_entity_id, target_field_key,
                        tone_preset, source_facts_snapshot_jsonb, suggested_payload_jsonb,
                        coaching_notes_jsonb, validation_report_jsonb, status,
                        provider_key, model_id, expires_at
                    ) VALUES (
                        :id, :workspace_id, :user_id, :capability_key,
                        :prompt_template_id, :target_domain, :target_parent_id,
                        :target_entity_type, :target_entity_id, :target_field_key,
                        :tone_preset, CAST(:facts AS jsonb), CAST(:suggested AS jsonb),
                        CAST(:coaching AS jsonb), CAST(:report AS jsonb), :status,
                        :provider_key, :model_id, :expires_at
                    )
                    """
                ),
                {
                    "id": suggestion_id,
                    "workspace_id": workspace_id,
                    "user_id": user_id,
                    "capability_key": capability,
                    "prompt_template_id": template_id,
                    "tone_preset": body["tone_preset"],
                    "facts": json.dumps(_stored_facts(source)),
                    "suggested": json.dumps(suggested) if suggested is not None else None,
                    "coaching": json.dumps({"schema_version": 1, "tips": coaching}),
                    "report": json.dumps(report),
                    "status": status,
                    "provider_key": response.provider_key,
                    "model_id": response.model_id,
                    "expires_at": expires_at,
                    **target,
                },
            )
            await self._ledger(
                session,
                workspace_id=workspace_id,
                user_id=user_id,
                suggestion_id=suggestion_id,
                capability=capability,
                response=response,
                outcome="SUCCEEDED" if passed else "VALIDATION_REJECTED",
                correlation_id=correlation_id,
            )
            if passed:
                await self._link_superseded(session, workspace_id, target, suggestion_id)
        if not passed:
            raise Problem(
                422,
                "AI_FABRICATION_BLOCKED",
                "Suggestion blocked",
                "The draft suggestion was blocked because it added facts that are not in your text."
            )
        return await self.get(user_id, workspace_id, suggestion_id)

    async def list_suggestions(
        self,
        user_id: UUID,
        workspace_id: UUID,
        *,
        status: str | None,
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "profile:read")
        clause = ""
        params: dict[str, object] = {"workspace_id": workspace_id}
        if status:
            clause = "AND status = :status"
            params["status"] = status
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            rows = await _rows(
                session,
                f"""
                SELECT * FROM ai_suggestions
                WHERE workspace_id = :workspace_id
                {clause}
                ORDER BY created_at DESC, id DESC
                LIMIT 50
                """,
                params,
            )
        return {
            "items": [_summary(row) for row in rows],
            "page_info": {"limit": 50, "has_next_page": False, "next_cursor": None},
        }

    async def get(
        self, user_id: UUID, workspace_id: UUID, suggestion_id: UUID
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "profile:read")
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            row = await _one(
                session,
                """
                SELECT * FROM ai_suggestions
                WHERE workspace_id = :workspace_id AND id = :id
                """,
                {"workspace_id": workspace_id, "id": suggestion_id},
            )
        if row is None:
            raise _missing_suggestion()
        return _detail(row)

    async def approve(
        self,
        user_id: UUID,
        workspace_id: UUID,
        suggestion_id: UUID,
        *,
        suggestion_version: int,
        target_expected_version: int,
        correlation_id: UUID,
    ) -> dict[str, object]:
        return await self._decide(
            user_id,
            workspace_id,
            suggestion_id,
            suggestion_version=suggestion_version,
            target_expected_version=target_expected_version,
            correlation_id=correlation_id,
            edited=None,
            status="APPROVED",
            action_key="ai.suggestion_approved",
        )

    async def edit_and_approve(
        self,
        user_id: UUID,
        workspace_id: UUID,
        suggestion_id: UUID,
        *,
        suggestion_version: int,
        target_expected_version: int,
        edited_payload: dict[str, object],
        correlation_id: UUID,
    ) -> dict[str, object]:
        return await self._decide(
            user_id,
            workspace_id,
            suggestion_id,
            suggestion_version=suggestion_version,
            target_expected_version=target_expected_version,
            correlation_id=correlation_id,
            edited=edited_payload,
            status="EDITED_AND_APPROVED",
            action_key="ai.suggestion_edited_and_approved",
        )

    async def reject(
        self,
        user_id: UUID,
        workspace_id: UUID,
        suggestion_id: UUID,
        *,
        suggestion_version: int,
        rejection_reason: str | None,
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "ai:decide")
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            row = await self._pending_for_update(
                session, workspace_id, suggestion_id, suggestion_version
            )
            await session.execute(
                text(
                    """
                    UPDATE ai_suggestions
                    SET status = 'REJECTED',
                        decided_by_user_id = :user_id,
                        decided_at = now(),
                        version = version + 1,
                        updated_at = now()
                    WHERE workspace_id = :workspace_id AND id = :id
                    """
                ),
                {"user_id": user_id, "workspace_id": workspace_id, "id": row["id"]},
            )
        body = await self.get(user_id, workspace_id, suggestion_id)
        if rejection_reason:
            body["rejection_reason"] = rejection_reason
        return body

    async def usage(self, user_id: UUID, workspace_id: UUID) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "workspace:read")
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            requests_used, tokens_used = await self._month_usage(session, workspace_id)
        return {
            "requests_used": requests_used,
            "tokens_used": tokens_used,
            "request_cap": self._settings.ai_monthly_request_cap,
            "token_cap": self._settings.ai_monthly_token_cap,
            "entitlement_limit_type": "UNLIMITED",
            "enabled_capabilities": sorted(self._settings.enabled_ai_capabilities_set()),
            "suggestion_ttl_days": self._settings.ai_suggestion_ttl_days,
        }

    async def ledger(self, user_id: UUID, workspace_id: UUID) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "workspace:read")
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            rows = await _rows(
                session,
                """
                SELECT id, created_at, capability_key, outcome_status, provider_key,
                       model_id, is_fallback_attempt, input_tokens, output_tokens
                FROM ai_usage_ledger
                WHERE workspace_id = :workspace_id
                ORDER BY created_at DESC, id DESC
                LIMIT 50
                """,
                {"workspace_id": workspace_id},
            )
        return {
            "items": [
                {
                    "id": str(row["id"]),
                    "created_at": _iso(row["created_at"]),
                    "capability_key": row["capability_key"],
                    "outcome_status": row["outcome_status"],
                    "provider_key": row["provider_key"],
                    "model_id": row["model_id"],
                    "is_fallback_attempt": row["is_fallback_attempt"],
                    "input_tokens": row["input_tokens"],
                    "output_tokens": row["output_tokens"],
                }
                for row in rows
            ],
            "page_info": {"limit": 50, "has_next_page": False, "next_cursor": None},
        }

    async def expire_due(self) -> int:
        async with self._session_factory() as session, session.begin():
            expired = await session.scalar(text("SELECT expire_stale_ai_suggestions()"))
        return int(expired or 0)

    async def rollup_usage(self) -> int:
        async with self._session_factory() as session, session.begin():
            rows = await _rows(session, "SELECT * FROM rollup_ai_usage_metrics()", {})
        month = datetime.now(UTC).strftime("%Y-%m")
        for row in rows:
            key = f"pb:{self._settings.app_env}:v1:ai:usage:{row['workspace_id']}:{month}"
            await self._redis.set(
                key,
                json.dumps(
                    {"requests": _as_int(row["requests"]), "tokens": _as_int(row["tokens"])}
                ),
                ex=86_400,
            )
        return len(rows)

    async def _decide(
        self,
        user_id: UUID,
        workspace_id: UUID,
        suggestion_id: UUID,
        *,
        suggestion_version: int,
        target_expected_version: int,
        correlation_id: UUID,
        edited: dict[str, object] | None,
        status: str,
        action_key: str,
    ) -> dict[str, object]:
        role = await self._allow(user_id, workspace_id, "ai:decide")
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            row = await self._pending_for_update(
                session, workspace_id, suggestion_id, suggestion_version
            )
            captured = _captured_version(row)
            if captured != target_expected_version:
                raise _conflict(captured)
            payload = edited if edited is not None else _apply_payload(row)
            target = _target_from_row(row)
            new_version = await self._texts.apply(
                session, workspace_id, target, payload, target_expected_version
            )
            await session.execute(
                text(
                    """
                    UPDATE ai_suggestions
                    SET status = :status,
                        approved_final_payload_jsonb = CAST(:approved AS jsonb),
                        decided_by_user_id = :user_id,
                        decided_at = now(),
                        version = version + 1,
                        updated_at = now()
                    WHERE workspace_id = :workspace_id AND id = :id
                    """
                ),
                {
                    "status": status,
                    "approved": json.dumps(payload),
                    "user_id": user_id,
                    "workspace_id": workspace_id,
                    "id": suggestion_id,
                },
            )
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role=role,
                workspace_id=workspace_id,
                action_key=action_key,
                target_entity_type=str(row["target_entity_type"]),
                target_entity_id=str(row["target_entity_id"]),
                correlation_id=correlation_id,
                metadata_json=json.dumps(
                    {
                        "schema_version": 1,
                        "suggestion_id": str(suggestion_id),
                        "capability_key": row["capability_key"],
                    }
                ),
            )
        body = await self.get(user_id, workspace_id, suggestion_id)
        body["target_version"] = new_version
        return body

    async def _generate(
        self,
        capability: str,
        facts: dict[str, object],
        source: Mapping[str, object],
    ) -> tuple[bool, dict[str, object], dict[str, object] | None, list[str], LLMTaskResponse]:
        request = LLMTaskRequest(
            capability_key=capability,
            prompt_version=PROMPT_VERSION,
            system_instructions=SYSTEM_TEMPLATE,
            grounded_facts=facts,
        )
        try:
            response = await self._gateway.complete(request)
        except ProviderUnavailable as exc:
            raise Problem(
                502,
                "AI_PROVIDERS_UNAVAILABLE",
                "Suggestion unavailable",
                "The suggestion could not be generated. Your saved text was not changed.",
            ) from exc
        suggested, coaching = _split_model_payload(response.structured_payload, source)
        report = validate_grounding(
            str(source["text"]),
            "\n".join(_payload_lines(suggested)),
            _anchors(source),
        )
        if not report["passed"]:
            repair = LLMTaskRequest(
                capability_key=capability,
                prompt_version=PROMPT_VERSION,
                system_instructions=SYSTEM_TEMPLATE,
                grounded_facts=facts,
                repair=True,
            )
            try:
                response = await self._gateway.complete(repair)
            except ProviderUnavailable as exc:
                raise Problem(
                    502,
                    "AI_PROVIDERS_UNAVAILABLE",
                    "Suggestion unavailable",
                    "The suggestion could not be generated. Your saved text was not changed.",
                ) from exc
            suggested, coaching = _split_model_payload(response.structured_payload, source)
            report = validate_grounding(
                str(source["text"]),
                "\n".join(_payload_lines(suggested)),
                _anchors(source),
                repair_retry_used=True,
            )
        if report["passed"]:
            return True, report, suggested, coaching, response
        return False, report, None, coaching, response

    async def _template_id(self, user_id: UUID, workspace_id: UUID, capability: str) -> UUID:
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            template_id = await session.scalar(
                text(
                    """
                    SELECT id FROM ai_prompt_templates
                    WHERE capability_key = :capability_key AND is_active_default = true
                    """
                ),
                {"capability_key": capability},
            )
        if not isinstance(template_id, UUID):
            raise _capability_disabled(capability)
        return template_id

    async def _require_allowance(self, session: AsyncSession, workspace_id: UUID) -> None:
        requests_used, tokens_used = await self._month_usage(session, workspace_id)
        requests_ok = await self._entitlements.check("AI_MONTHLY_REQUESTS", used=requests_used)
        tokens_ok = await self._entitlements.check("AI_MONTHLY_TOKENS", used=tokens_used)
        if not requests_ok or not _within_cap(requests_used, self._settings.ai_monthly_request_cap):
            raise Problem(
                403,
                "ENTITLEMENT_LIMIT_REACHED",
                "AI allowance reached",
                "This workspace cannot request another suggestion right now.",
                meta={"capability_key": "AI_MONTHLY_REQUESTS"},
            )
        if not tokens_ok or not _within_cap(tokens_used, self._settings.ai_monthly_token_cap):
            raise Problem(
                403,
                "ENTITLEMENT_LIMIT_REACHED",
                "AI allowance reached",
                "This workspace cannot request another suggestion right now.",
                meta={"capability_key": "AI_MONTHLY_TOKENS"},
            )

    async def _month_usage(self, session: AsyncSession, workspace_id: UUID) -> tuple[int, int]:
        row = await _one(
            session,
            """
            SELECT count(*) AS requests_used,
                   coalesce(sum(input_tokens + output_tokens), 0) AS tokens_used
            FROM ai_usage_ledger
            WHERE workspace_id = :workspace_id
              AND created_at >= date_trunc('month', now())
            """,
            {"workspace_id": workspace_id},
        )
        if row is None:
            return 0, 0
        return _as_int(row["requests_used"]), _as_int(row["tokens_used"])

    async def _supersede(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        target: dict[str, object],
        new_id: UUID,
    ) -> None:
        del new_id
        await session.execute(
            text(
                """
                UPDATE ai_suggestions
                SET status = 'SUPERSEDED', version = version + 1, updated_at = now()
                WHERE workspace_id = :workspace_id
                  AND status = 'PENDING_REVIEW'
                  AND target_domain = :target_domain
                  AND target_parent_id = :target_parent_id
                  AND target_entity_id = :target_entity_id
                  AND target_field_key = :target_field_key
                """
            ),
            {"workspace_id": workspace_id, **target},
        )

    async def _link_superseded(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        target: dict[str, object],
        new_id: UUID,
    ) -> None:
        await session.execute(
            text(
                """
                UPDATE ai_suggestions
                SET superseded_by_suggestion_id = :new_id
                WHERE workspace_id = :workspace_id
                  AND status = 'SUPERSEDED'
                  AND superseded_by_suggestion_id IS NULL
                  AND target_domain = :target_domain
                  AND target_parent_id = :target_parent_id
                  AND target_entity_id = :target_entity_id
                  AND target_field_key = :target_field_key
                """
            ),
            {"workspace_id": workspace_id, "new_id": new_id, **target},
        )

    async def _pending_for_update(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        suggestion_id: UUID,
        suggestion_version: int,
    ) -> dict[str, object]:
        row = await _one(
            session,
            """
            SELECT * FROM ai_suggestions
            WHERE workspace_id = :workspace_id AND id = :id
            FOR UPDATE
            """,
            {"workspace_id": workspace_id, "id": suggestion_id},
        )
        if row is None:
            raise _missing_suggestion()
        version = _as_int(row["version"])
        if version != suggestion_version:
            raise _conflict(version)
        if row["status"] != "PENDING_REVIEW":
            raise Problem(
                409,
                "INVALID_STATE_TRANSITION",
                "Suggestion is closed",
                "This suggestion is no longer waiting for review.",
            )
        return row

    async def _ledger(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        user_id: UUID,
        suggestion_id: UUID,
        capability: str,
        response: object,
        outcome: str,
        correlation_id: UUID,
    ) -> None:
        provider_key = getattr(response, "provider_key", "OPENAI")
        await session.execute(
            text(
                """
                INSERT INTO ai_usage_ledger (
                    workspace_id, user_id, ai_suggestion_id, capability_key, provider_key,
                    is_fallback_attempt, model_id, prompt_version, input_tokens, output_tokens,
                    cached_input_tokens, estimated_cost_micros_usd, latency_ms, outcome_status,
                    provider_request_id, correlation_id
                ) VALUES (
                    :workspace_id, :user_id, :suggestion_id, :capability_key, :provider_key,
                    :is_fallback, :model_id, :prompt_version, :input_tokens, :output_tokens,
                    :cached_input_tokens, 0, :latency_ms, :outcome_status,
                    :provider_request_id, :correlation_id
                )
                """
            ),
            {
                "workspace_id": workspace_id,
                "user_id": user_id,
                "suggestion_id": suggestion_id,
                "capability_key": capability,
                "provider_key": provider_key,
                "is_fallback": bool(getattr(response, "is_fallback", False)),
                "model_id": getattr(response, "model_id", "fake-gateway"),
                "prompt_version": PROMPT_VERSION,
                "input_tokens": int(getattr(response, "input_tokens", 0)),
                "output_tokens": int(getattr(response, "output_tokens", 0)),
                "cached_input_tokens": int(getattr(response, "cached_input_tokens", 0)),
                "latency_ms": int(getattr(response, "latency_ms", 0)),
                "outcome_status": outcome,
                "provider_request_id": getattr(response, "provider_request_id", None),
                "correlation_id": correlation_id,
            },
        )

    def _require_capability(self, capability: str, entity_type: str, field_key: str) -> None:
        enabled = self._settings.enabled_ai_capabilities_set()
        if capability == DISABLED_UNTIL_DECIDED or capability not in enabled:
            raise _capability_disabled(capability)
        expected = CAPABILITY_TARGET.get(capability)
        if expected is None or (entity_type, field_key) != (expected[0], expected[1]):
            raise Problem(
                422,
                "VALIDATION_ERROR",
                "Validation failed",
                "That capability does not match the selected field.",
            )

    async def _allow(self, user_id: UUID, workspace_id: UUID, permission: str) -> str:
        role = await self._roles.active_role(user_id, workspace_id)
        if role is None:
            raise Problem(
                404, "WORKSPACE_NOT_FOUND", "Workspace not found", "Workspace was not found."
            )
        if not self._allows(role, permission):
            raise Problem(
                403,
                "INSUFFICIENT_ROLE_PERMISSION",
                "Permission denied",
                "You cannot perform that AI action.",
                meta={"required_permission": permission},
            )
        return role


def _as_int(value: object) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    raise Problem(422, "VALIDATION_ERROR", "Validation failed", "A number was not valid.")


def _within_cap(used: int, cap: int | None) -> bool:
    if cap is None:
        return True
    return used < cap


def _capability_disabled(capability: str) -> Problem:
    question = "OQ-RES-04" if capability == DISABLED_UNTIL_DECIDED else "OQ-AI-02"
    return Problem(
        403,
        "CAPABILITY_NOT_ENABLED",
        "Capability not enabled",
        "That AI capability is not enabled.",
        meta={"capability_key": capability, "open_question": question},
    )


def _target(body: Mapping[str, object]) -> dict[str, object]:
    return {
        "target_domain": body["target_domain"],
        "target_parent_id": body["target_parent_id"],
        "target_entity_type": body["target_entity_type"],
        "target_entity_id": body["target_entity_id"],
        "target_field_key": body["target_field_key"],
    }


def _target_from_row(row: Mapping[str, object]) -> dict[str, object]:
    return {
        "target_domain": row["target_domain"],
        "target_parent_id": row["target_parent_id"],
        "target_entity_type": row["target_entity_type"],
        "target_entity_id": row["target_entity_id"],
        "target_field_key": row["target_field_key"],
    }


def _grounded_facts(body: Mapping[str, object], source: Mapping[str, object]) -> dict[str, object]:
    capability = str(body["capability_key"])
    kind = str(source["value_kind"])
    anchors = source["anchors"] if isinstance(source["anchors"], dict) else {}
    facts: dict[str, object] = {
        "schema_version": 1,
        "capability_key": capability,
        "tone_preset": body["tone_preset"],
        "value_kind": kind,
        "immutable_anchors": {str(key): str(value) for key, value in anchors.items()},
        "user_supplied_text": [],
        "highlights": [],
    }
    if kind == "HIGHLIGHT_LIST":
        facts["highlights"] = source["highlights"]
    else:
        facts["user_supplied_text"] = [str(source["text"])]
    return facts


def _stored_facts(source: Mapping[str, object]) -> dict[str, object]:
    bullets = source["text"].split("\n") if isinstance(source["text"], str) else []
    return {
        "schema_version": 1,
        "captured_target_version": _as_int(source["version"]),
        "immutable_anchors": source["anchors"],
        "user_supplied_text_or_bullets": [line for line in bullets if line],
        "allowed_skill_names": [],
        "target_role_context": None,
    }


def _split_model_payload(
    payload: Mapping[str, object], source: Mapping[str, object]
) -> tuple[dict[str, object], list[str]]:
    notes = payload.get("coaching_notes")
    coaching = [str(item) for item in notes if str(item).strip()] if isinstance(notes, list) else []
    if str(source["value_kind"]) == "HIGHLIGHT_LIST":
        raw = payload.get("highlights")
        highlights: list[dict[str, str]] = []
        if isinstance(raw, list):
            for item in raw:
                if not isinstance(item, dict):
                    continue
                suggested = item.get("suggested_text")
                if not isinstance(suggested, str) or not suggested.strip():
                    continue
                highlights.append(
                    {
                        "highlight_id": str(item.get("highlight_id")),
                        "suggested_text": suggested.strip(),
                    }
                )
        return {
            "schema_version": 1,
            "value_kind": "HIGHLIGHT_LIST",
            "highlights": highlights,
        }, coaching
    suggested = payload.get("suggested_text")
    if not isinstance(suggested, str) or not suggested.strip():
        suggested = ""
    return {
        "schema_version": 1,
        "value_kind": "PLAIN_TEXT",
        "text": suggested.strip(),
    }, coaching


def _payload_lines(suggested: Mapping[str, object] | None) -> list[str]:
    if suggested is None:
        return []
    if suggested.get("value_kind") == "HIGHLIGHT_LIST":
        items = suggested.get("highlights")
        if isinstance(items, list):
            return [
                str(item["suggested_text"])
                for item in items
                if isinstance(item, dict) and isinstance(item.get("suggested_text"), str)
            ]
        return []
    text_value = suggested.get("text")
    return [text_value] if isinstance(text_value, str) else []


def _apply_payload(row: Mapping[str, object]) -> dict[str, object]:
    payload = row["suggested_payload_jsonb"]
    if not isinstance(payload, dict):
        raise Problem(422, "VALIDATION_ERROR", "Validation failed", "The suggestion has no text.")
    if payload.get("value_kind") == "HIGHLIGHT_LIST":
        items = payload.get("highlights")
        highlights = []
        if isinstance(items, list):
            for item in items:
                if isinstance(item, dict):
                    highlights.append(
                        {
                            "highlight_id": item.get("highlight_id"),
                            "text": item.get("suggested_text"),
                        }
                    )
        return {"value_kind": "HIGHLIGHT_LIST", "highlights": highlights}
    return {"value_kind": "PLAIN_TEXT", "text": payload.get("text")}


def _anchors(source: Mapping[str, object]) -> dict[str, str]:
    raw = source.get("anchors")
    if not isinstance(raw, dict):
        return {}
    return {str(key): str(value) for key, value in raw.items() if isinstance(value, str)}


def _captured_version(row: Mapping[str, object]) -> int:
    facts = row["source_facts_snapshot_jsonb"]
    if isinstance(facts, dict) and isinstance(facts.get("captured_target_version"), int):
        return _as_int(facts["captured_target_version"])
    return 0


def _summary(row: Mapping[str, object]) -> dict[str, object]:
    return {
        "id": str(row["id"]),
        "status": row["status"],
        "capability_key": row["capability_key"],
        "target_field_key": row["target_field_key"],
        "target_domain": row["target_domain"],
        "created_at": _iso(row["created_at"]),
        "expires_at": _iso(row["expires_at"]),
    }


def _detail(row: Mapping[str, object]) -> dict[str, object]:
    raw_facts = row["source_facts_snapshot_jsonb"]
    facts = raw_facts if isinstance(raw_facts, dict) else {}
    return {
        "id": str(row["id"]),
        "status": row["status"],
        "capability_key": row["capability_key"],
        "target": {
            "target_domain": row["target_domain"],
            "target_parent_id": str(row["target_parent_id"]),
            "target_entity_type": row["target_entity_type"],
            "target_entity_id": str(row["target_entity_id"]),
            "target_field_key": row["target_field_key"],
            "captured_target_version": _captured_version(row),
        },
        "original_facts": {
            "immutable_anchors": facts.get("immutable_anchors") or {},
            "user_supplied_text_or_bullets": facts.get("user_supplied_text_or_bullets") or [],
        },
        "suggested_payload": row["suggested_payload_jsonb"],
        "coaching_notes": row["coaching_notes_jsonb"],
        "validation_report": row["validation_report_jsonb"],
        "provider_metadata": {
            "provider_key": row["provider_key"],
            "model_id": row["model_id"],
            "is_fallback": False,
            "prompt_version": PROMPT_VERSION,
        },
        "expires_at": _iso(row["expires_at"]),
        "version": row["version"],
        "created_at": _iso(row["created_at"]),
    }


def _iso(value: object) -> str | None:
    if isinstance(value, datetime):
        return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return None


def _missing_suggestion() -> Problem:
    return Problem(
        404, "RESOURCE_NOT_FOUND", "Suggestion not found", "Suggestion was not found."
    )


def _conflict(current: int) -> Problem:
    return Problem(
        409,
        "CONCURRENCY_VERSION_MISMATCH",
        "Version conflict",
        "This field changed while you were reviewing. Reload the current text, then decide again.",
        meta={"current_version": current},
    )


async def _one(
    session: AsyncSession, sql: str, params: dict[str, object]
) -> dict[str, object] | None:
    result = await session.execute(text(sql), params)
    row = result.mappings().one_or_none()
    return dict(row) if row is not None else None


async def _rows(
    session: AsyncSession, sql: str, params: dict[str, object]
) -> list[dict[str, object]]:
    result = await session.execute(text(sql), params)
    return [dict(row) for row in result.mappings()]
