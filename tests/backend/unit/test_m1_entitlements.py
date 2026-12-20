"""Entitlement evaluation reads row values and does not hardcode a commercial amount."""

from pathlib import Path

from app.modules.billing.domain.entitlements import entitlement_allows

SOURCE = (
    Path(__file__).resolve().parents[3]
    / "src"
    / "backend"
    / "app"
    / "modules"
    / "billing"
    / "domain"
    / "entitlements.py"
)


def test_unlimited_and_cap_rows_evaluate_without_a_builtin_price() -> None:
    assert entitlement_allows("UNLIMITED", boolean_value=None, integer_value=None, used=99)
    assert entitlement_allows("INTEGER_CAP", boolean_value=None, integer_value=2, used=1)
    assert not entitlement_allows("INTEGER_CAP", boolean_value=None, integer_value=1, used=1)
    assert entitlement_allows("BOOLEAN", boolean_value=True, integer_value=None, used=0)
    text = SOURCE.read_text(encoding="utf-8").lower()
    assert "rupee" not in text
    assert "usd" not in text
    assert "free_tier" not in text
