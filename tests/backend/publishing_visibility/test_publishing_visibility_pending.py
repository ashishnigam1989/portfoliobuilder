"""The publishing visibility job exists in M0 and starts asserting behavior in M4."""

from pathlib import Path

import pytest

_MARKER = Path(__file__).with_name("SKIP_UNTIL_M4")


def test_publishing_visibility_waits_for_m4() -> None:
    if _MARKER.is_file():
        pytest.skip(
            "Publishing visibility suite starts in M4. Remove SKIP_UNTIL_M4 in that milestone."
        )
    pytest.fail("SKIP_UNTIL_M4 was removed. Add API-PUB-01 tests.")
