"""The AI guardrail job exists in M0 and starts asserting behavior in M6."""

from pathlib import Path

import pytest

_MARKER = Path(__file__).with_name("SKIP_UNTIL_M6")


def test_ai_guardrails_wait_for_m6() -> None:
    if _MARKER.is_file():
        pytest.skip(
            "AI guardrail suite starts in M6. Remove SKIP_UNTIL_M6 in that milestone."
        )
    pytest.fail("SKIP_UNTIL_M6 was removed. Add API-AI-01 and API-AI-02 tests.")
