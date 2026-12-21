"""In-process gateway and failover.

Live vendor HTTP is not constructed here. Blank keys, and tests, use this
module so a suggestion run cannot call OpenAI or Anthropic.
"""

import json
from typing import cast

from app.modules.ai.domain.gateway import LLMTaskRequest, LLMTaskResponse, ProviderUnavailable

_TIP = (
    "If you measured a result, add that number yourself. "
    "Coaching notes are not saved with the suggestion."
)
_FAKE_MODEL = "fake-gateway"


def paraphrase(text: str, limit: int) -> str:
    cleaned = " ".join(text.split())
    candidate = f"clear wording: {cleaned}"
    if len(candidate) <= limit:
        return candidate
    if cleaned and not cleaned.endswith(".") and len(cleaned) + 1 <= limit:
        return f"{cleaned}."
    return cleaned


def _tokens(payload: object) -> int:
    return max(1, len(json.dumps(payload, default=str)) // 4)


class LocalParaphraseGateway:
    """Rewrites only the supplied facts. It does not open a network connection."""

    async def complete(self, request: LLMTaskRequest) -> LLMTaskResponse:
        facts = request.grounded_facts
        if facts.get("value_kind") == "HIGHLIGHT_LIST":
            highlights: list[dict[str, object]] = []
            raw = facts.get("highlights")
            if isinstance(raw, list):
                for item in raw:
                    if not isinstance(item, dict):
                        continue
                    highlights.append(
                        {
                            "highlight_id": item.get("highlight_id"),
                            "suggested_text": paraphrase(str(item.get("text") or ""), 400),
                        }
                    )
            payload: dict[str, object] = {"highlights": highlights, "coaching_notes": [_TIP]}
        else:
            supplied = facts.get("user_supplied_text")
            text = ""
            if isinstance(supplied, list) and supplied:
                text = str(supplied[0])
            limit = 180 if request.capability_key == "AI_IMPROVE_HEADLINE" else 3000
            payload = {"suggested_text": paraphrase(text, limit), "coaching_notes": [_TIP]}
        return LLMTaskResponse(
            provider_key="OPENAI",
            model_id=_FAKE_MODEL,
            is_fallback=False,
            structured_payload=payload,
            input_tokens=_tokens(facts),
            output_tokens=_tokens(payload),
            latency_ms=0,
            provider_request_id=None,
        )


class ScriptedAIGateway:
    """Test double. Queued payloads win, then a sticky payload, then a paraphrase."""

    def __init__(self) -> None:
        self.requests: list[LLMTaskRequest] = []
        self._queued: list[dict[str, object]] = []
        self.sticky: dict[str, object] | None = None

    def push(self, payload: dict[str, object]) -> None:
        self._queued.append(payload)

    def always(self, payload: dict[str, object]) -> None:
        self.sticky = payload

    async def complete(self, request: LLMTaskRequest) -> LLMTaskResponse:
        self.requests.append(request)
        if self._queued:
            payload = self._queued.pop(0)
        elif self.sticky is not None:
            payload = self.sticky
        else:
            return await LocalParaphraseGateway().complete(request)
        return LLMTaskResponse(
            provider_key="OPENAI",
            model_id=_FAKE_MODEL,
            is_fallback=False,
            structured_payload=payload,
            input_tokens=_tokens(request.grounded_facts),
            output_tokens=_tokens(payload),
            latency_ms=1,
            provider_request_id="scripted",
        )


class FailoverGateway:
    def __init__(self, primary: object, fallback: object) -> None:
        self._primary = primary
        self._fallback = fallback

    async def complete(self, request: LLMTaskRequest) -> LLMTaskResponse:
        primary = self._primary
        fallback = self._fallback
        try:
            raw = await primary.complete(request)  # type: ignore[attr-defined]
        except ProviderUnavailable:
            raw = await fallback.complete(request)  # type: ignore[attr-defined]
            response = cast(LLMTaskResponse, raw)
            response.is_fallback = True
            return response
        response = cast(LLMTaskResponse, raw)
        response.is_fallback = False
        return response


def build_gateway(*, openai_api_key: str, anthropic_api_key: str) -> LocalParaphraseGateway:
    """Return an in-process gateway.

    A set key does not open a socket in this milestone. Tests bind
    ``ScriptedAIGateway`` through ``AIService.bind_gateway``.
    """

    del openai_api_key, anthropic_api_key
    return LocalParaphraseGateway()
