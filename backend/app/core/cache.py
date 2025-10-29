"""
Caching utilities for the application
"""
import functools
import json
import logging
from typing import Any, Callable

from redis import Redis

logger = logging.getLogger(__name__)


def redis_cache(
        ttl: int = 3600,
        key_prefix: str = "",
        serializer: Callable = json.dumps,
        deserializer: Callable = json.loads
) -> Callable:
    """
    Redis cache decorator that can be used to cache function results

    Args:
        ttl: Time to live in seconds. Defaults to 1 hour.
        key_prefix: Prefix to add to cache keys
        serializer: Function to serialize data before storing in Redis
        deserializer: Function to deserialize data after retrieving from Redis
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            # Generate cache key from function name and arguments
            cache_key = f"{key_prefix}:{func.__name__}:{hash(str(args))}-{hash(str(kwargs))}"

            # Get Redis connection from app state
            redis: Redis = kwargs.get('redis_client', None)
            if not redis:
                logger.warning(f"Cache: No Redis client available for {func.__name__}, skipping cache")
                return await func(*args, **kwargs)

            try:
                # Try to get from cache first
                cached_value = redis.get(cache_key)
                if cached_value:
                    logger.debug(f"Cache hit for {func.__name__}")
                    return deserializer(cached_value)

                # If not in cache, compute value
                logger.debug(f"💫 Cache miss for {func.__name__}, computing...")
                value = await func(*args, **kwargs)

                # Store in cache (Redis is sync, not async)
                redis.setex(
                    name=cache_key,
                    time=ttl,
                    value=serializer(value)
                )
                return value

            except Exception as e:
                logger.error(f"Cache error for {func.__name__}: {str(e)}")
                # On any cache error, compute value directly
                return await func(*args, **kwargs)

        return wrapper

    return decorator
