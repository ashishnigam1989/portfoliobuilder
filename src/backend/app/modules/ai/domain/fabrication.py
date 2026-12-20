"""Deterministic grounding checks. Model prose is not shown until these pass."""

import re
from collections.abc import Iterable

MIN_SOURCE_CHARS = 15

_NUMBER = re.compile(
    r"(?<![A-Za-z])(?:[$₹€£]\s*)?\d+(?:[.,]\d+)?(?:\s?(?:%|x|k|m|cr|lakh))?",
    re.IGNORECASE,
)
_PLACEHOLDER = re.compile(r"\[[^\]\n]{1,80}\]|<Company>|\bX%", re.IGNORECASE)
_CAPITAL = re.compile(r"\b[A-Z][A-Za-z0-9&.'-]{2,}\b")
_WORD = re.compile(r"[A-Za-z0-9&'-]+")


def source_is_sufficient(text: str) -> bool:
    return len(text.strip()) >= MIN_SOURCE_CHARS


def numeric_tokens(text: str) -> list[str]:
    found: list[str] = []
    for match in _NUMBER.finditer(text):
        token = re.sub(r"\s+", "", match.group(0)).lower()
        if token:
            found.append(token)
    return found


def _unique(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            ordered.append(item)
    return ordered


def validate_grounding(
    source_text: str,
    suggested_text: str,
    anchors: dict[str, str],
    *,
    repair_retry_used: bool = False,
) -> dict[str, object]:
    """Block numbers, employers, and placeholders that are absent from the source."""

    source_blob = " ".join([source_text, *anchors.values()])
    source_numbers = set(numeric_tokens(source_blob))
    output_numbers = numeric_tokens(suggested_text)
    invented = [token for token in output_numbers if token not in source_numbers]
    placeholders = _unique(_PLACEHOLDER.findall(suggested_text))
    source_words = {word.lower() for word in _WORD.findall(source_blob)}
    entities = _unique(
        word for word in _CAPITAL.findall(suggested_text) if word.lower() not in source_words
    )
    return {
        "schema_version": 1,
        "passed": not invented and not placeholders and not entities,
        "numeric_tokens_in_source": sorted(source_numbers),
        "numeric_tokens_in_output": output_numbers,
        "invented_numbers_blocked": invented,
        "placeholder_tokens_blocked": placeholders,
        "protected_entity_mismatch": entities,
        "repair_retry_used": repair_retry_used,
    }
