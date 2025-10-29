"""
Tests for core.cache module - redis_cache decorator
"""
import json
import os
import sys
from unittest.mock import Mock

import pytest

# Ensure backend root on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.core.cache import redis_cache


@pytest.mark.asyncio
async def test_redis_cache_no_client():
    """Test redis_cache decorator when no redis client is provided"""
    call_count = 0

    @redis_cache(ttl=60, key_prefix="test")
    async def test_func(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        return {"result": "computed"}

    # Call without redis_client - should execute function directly
    result = await test_func(arg1="value1")
    assert result == {"result": "computed"}
    assert call_count == 1


@pytest.mark.asyncio
async def test_redis_cache_hit():
    """Test redis_cache when value exists in cache"""
    mock_redis = Mock()
    mock_redis.get.return_value = json.dumps({"result": "cached"})

    call_count = 0

    @redis_cache(ttl=60, key_prefix="test")
    async def test_func(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        return {"result": "computed"}

    # Call with redis_client - should hit cache
    result = await test_func(arg1="value1", redis_client=mock_redis)
    assert result == {"result": "cached"}
    assert call_count == 0  # Function not called
    mock_redis.get.assert_called_once()


@pytest.mark.asyncio
async def test_redis_cache_miss_and_set():
    """Test redis_cache when value not in cache - compute and store"""
    mock_redis = Mock()
    mock_redis.get.return_value = None  # Cache miss

    call_count = 0

    @redis_cache(ttl=120, key_prefix="test")
    async def test_func(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        return {"result": "computed"}

    # Call with redis_client - cache miss, should compute and store
    result = await test_func(arg1="value1", redis_client=mock_redis)
    assert result == {"result": "computed"}
    assert call_count == 1  # Function called once
    mock_redis.get.assert_called_once()
    mock_redis.setex.assert_called_once()

    # Verify setex was called with correct TTL
    call_args = mock_redis.setex.call_args
    assert call_args.kwargs['time'] == 120
    assert json.loads(call_args.kwargs['value']) == {"result": "computed"}


@pytest.mark.asyncio
async def test_redis_cache_error_fallback():
    """Test redis_cache falls back to computing when cache errors"""
    mock_redis = Mock()
    mock_redis.get.side_effect = Exception("Redis connection error")

    call_count = 0

    @redis_cache(ttl=60, key_prefix="test")
    async def test_func(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        return {"result": "computed"}

    # Call with redis_client that errors - should fallback to compute
    result = await test_func(arg1="value1", redis_client=mock_redis)
    assert result == {"result": "computed"}
    assert call_count == 1  # Function called despite cache error


@pytest.mark.asyncio
async def test_redis_cache_custom_serializer():
    """Test redis_cache with custom serializer/deserializer"""
    mock_redis = Mock()
    mock_redis.get.return_value = None

    # Custom serializers that add prefix
    def custom_serializer(data):
        return f"CUSTOM:{json.dumps(data)}"

    def custom_deserializer(data):
        return json.loads(data.replace("CUSTOM:", ""))

    @redis_cache(ttl=60, key_prefix="test",
                 serializer=custom_serializer,
                 deserializer=custom_deserializer)
    async def test_func(*args, **kwargs):
        return {"result": "data"}

    result = await test_func(arg1="value1", redis_client=mock_redis)
    assert result == {"result": "data"}

    # Verify custom serializer was used
    call_args = mock_redis.setex.call_args
    assert call_args.kwargs['value'].startswith("CUSTOM:")


@pytest.mark.asyncio
async def test_redis_cache_key_generation():
    """Test that cache keys are generated from function name and args"""
    mock_redis = Mock()
    mock_redis.get.return_value = None

    @redis_cache(ttl=60, key_prefix="myprefix")
    async def my_function(*args, **kwargs):
        return "result"

    await my_function("arg1", "arg2", kwarg1="val1", redis_client=mock_redis)

    # Verify cache key contains prefix and function name
    cache_key = mock_redis.get.call_args[0][0]
    assert cache_key.startswith("myprefix:my_function:")
