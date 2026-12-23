"""Pytest environment isolation so automated tests never touch live external services."""

import pytest

from app.core.config import get_settings
from app.core.rate_limit import rate_limiter


@pytest.fixture(autouse=True)
def _isolate_live_external_services(monkeypatch):
    """Default external Cloudinary config to empty and reset rate limits per test."""
    monkeypatch.setenv("CLOUDINARY_CLOUD_NAME", "")
    monkeypatch.setenv("CLOUDINARY_API_KEY", "")
    monkeypatch.setenv("CLOUDINARY_API_SECRET", "")
    get_settings.cache_clear()
    rate_limiter.reset()
    yield
    rate_limiter.reset()
    get_settings.cache_clear()
