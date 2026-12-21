"""Provider-agnostic gateway values. Adapters live outside the domain layer."""

from dataclasses import dataclass


class ProviderUnavailable(Exception):
    """The selected provider did not return a usable structured payload."""


@dataclass(frozen=True)
class LLMTaskRequest:
    capability_key: str
    prompt_version: str
    system_instructions: str
    grounded_facts: dict[str, object]
    max_output_tokens: int = 800
    temperature: float = 0.2
    repair: bool = False


@dataclass
class LLMTaskResponse:
    provider_key: str
    model_id: str
    is_fallback: bool
    structured_payload: dict[str, object]
    input_tokens: int
    output_tokens: int
    cached_input_tokens: int = 0
    latency_ms: int = 0
    provider_request_id: str | None = None
