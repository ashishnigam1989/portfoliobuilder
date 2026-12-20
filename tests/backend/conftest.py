"""Shared backend test hooks."""

import pytest

from app.core.config import get_settings


@pytest.fixture(autouse=True)
def _reset_cached_settings() -> object:
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
