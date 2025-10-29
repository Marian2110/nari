import asyncio
import os
import sys
from unittest.mock import AsyncMock, patch

import pytest

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.v2.input_moderation_service import InputModerationService
from app.infrastructure.moderation.azure_content_safety import ContentSafetyResult


@pytest.mark.asyncio
async def test_empty_and_too_long_messages():
    svc = InputModerationService(timeout_seconds=0.01, redis_client=None)
    res = await svc.validate_input_async("")
    assert res.is_allowed is False and "gol" in res.reason

    long_msg = "x" * 10001
    res2 = await svc.validate_input_async(long_msg)
    assert res2.is_allowed is False and "prea lung" in res2.reason


@pytest.mark.asyncio
async def test_cache_hit_short_circuits(monkeypatch):
    class FakeRedis:
        def __init__(self):
            self.store = {}

        def get(self, key):
            from json import dumps
            return dumps({
                'is_allowed': True,
                'reason': 'cached',
                'confidence': 0.9,
                'categories': ['safe'],
                'category_scores': {'safe': 0.1},
                'severity_levels': None
            })

        def setex(self, *a, **k):
            self.store[a[0]] = a[2]

    svc = InputModerationService(timeout_seconds=0.01, redis_client=FakeRedis())
    # Patch content safety so it would fail if called
    svc.content_safety.moderate_content_async = AsyncMock(side_effect=AssertionError("should not be called"))
    out = await svc.validate_input_async("hello world")
    assert out.is_allowed is True and out.reason == "cached"


@pytest.mark.asyncio
async def test_api_success_and_cache_write(monkeypatch):
    class FakeRedis:
        def __init__(self):
            self.set_calls = []

        def get(self, key):
            return None

        def setex(self, key, ttl, value):
            self.set_calls.append((key, ttl, value))

    svc = InputModerationService(timeout_seconds=0.01, redis_client=FakeRedis())
    svc.content_safety.moderate_content_async = AsyncMock(
        return_value=ContentSafetyResult(is_allowed=True, reason="ok", confidence=1.0))

    out = await svc.validate_input_async("hello")
    assert out.is_allowed is True
    # Ensure a cache write occurred (either result or timeout path)
    assert len(svc.redis_client.set_calls) >= 1


@pytest.mark.asyncio
async def test_timeout_fallback_and_cache(monkeypatch):
    class FakeRedis:
        def __init__(self):
            self.set_calls = []

        def get(self, key):
            return None

        def setex(self, key, ttl, value):
            self.set_calls.append((key, ttl, value))

    svc = InputModerationService(timeout_seconds=0.01, redis_client=FakeRedis())
    # Simulate long running by making wait_for raise TimeoutError
    with patch("asyncio.wait_for", side_effect=asyncio.TimeoutError()):
        out = await svc.validate_input_async("content")
        assert out.is_allowed is True and "prudență" in out.reason
        # A timeout cache entry should be set
        assert any(':timeout' in k for (k, _, _) in svc.redis_client.set_calls)


@pytest.mark.asyncio
async def test_service_error_fallback():
    svc = InputModerationService(timeout_seconds=0.01, redis_client=None)
    svc.content_safety.moderate_content_async = AsyncMock(side_effect=RuntimeError("boom"))
    out = await svc.validate_input_async("msg")
    assert out.is_allowed is True and "temporar" in out.reason
