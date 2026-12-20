"""M6 rules that do not need Postgres: grounding, caps, and failover."""

from app.core.config import Settings
from app.modules.ai.domain.capabilities import DISABLED_UNTIL_DECIDED
from app.modules.ai.domain.fabrication import source_is_sufficient, validate_grounding
from app.modules.ai.domain.gateway import LLMTaskRequest, LLMTaskResponse, ProviderUnavailable
from app.modules.ai.infrastructure.adapters.gateway import FailoverGateway, paraphrase


def test_short_source_notes_are_not_sufficient() -> None:
    assert source_is_sufficient("Too short") is False
    assert source_is_sufficient("Backend engineer building tools") is True


def test_invented_number_and_employer_fail_grounding() -> None:
    report = validate_grounding(
        "Built a webhook retry worker.",
        "Increased revenue by 42% at Initech.",
        {"organization_name": "Acme Payments"},
    )
    assert report["passed"] is False
    assert "42%" in report["invented_numbers_blocked"]
    assert "Initech" in report["protected_entity_mismatch"]


def test_placeholder_is_blocked_and_source_number_is_kept() -> None:
    blocked = validate_grounding("Handled 3 gateways.", "Handled [Insert Metric] gateways.", {})
    assert blocked["passed"] is False
    assert blocked["placeholder_tokens_blocked"]
    kept = validate_grounding(
        "Handled 3 gateways at Acme Payments.",
        "Handled 3 gateways at Acme Payments with clearer wording.",
        {},
    )
    assert kept["passed"] is True
    assert kept["invented_numbers_blocked"] == []


def test_default_settings_do_not_set_a_commercial_quota() -> None:
    settings = Settings()
    assert settings.ai_monthly_request_cap is None
    assert settings.ai_monthly_token_cap is None
    assert settings.ai_suggestion_ttl_days == 30
    assert DISABLED_UNTIL_DECIDED not in settings.enabled_ai_capabilities_set()
    assert "AI_IMPROVE_HEADLINE" in settings.enabled_ai_capabilities_set()


def test_paraphrase_does_not_add_a_number() -> None:
    rewritten = paraphrase("Built a webhook retry worker", 180)
    assert "42" not in rewritten
    assert rewritten.startswith("clear wording:")


class _Down:
    async def complete(self, request: LLMTaskRequest) -> LLMTaskResponse:
        del request
        raise ProviderUnavailable("primary")


class _Backup:
    def __init__(self) -> None:
        self.called = False

    async def complete(self, request: LLMTaskRequest) -> LLMTaskResponse:
        self.called = True
        return LLMTaskResponse(
            provider_key="ANTHROPIC",
            model_id="backup",
            is_fallback=False,
            structured_payload={"suggested_text": request.capability_key},
            input_tokens=1,
            output_tokens=1,
        )


async def test_failover_uses_the_backup_gateway_without_a_network_call() -> None:
    backup = _Backup()
    gateway = FailoverGateway(_Down(), backup)
    response = await gateway.complete(
        LLMTaskRequest(
            capability_key="AI_IMPROVE_HEADLINE",
            prompt_version="v1.0.0",
            system_instructions="closed world",
            grounded_facts={"schema_version": 1},
        )
    )
    assert backup.called is True
    assert response.is_fallback is True
    assert response.provider_key == "ANTHROPIC"
