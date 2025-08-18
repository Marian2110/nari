"""
Redis Cache Service for Document Processing

Handles caching of chunks, embeddings, and job metadata with support for:
- Local Redis development
- Azure Cache for Redis production  
- Automatic TTL and cleanup
- Fallback to in-memory cache if Redis unavailable
"""

import json
import logging
import pickle
import ssl
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

import redis

from app.core.config import settings

logger = logging.getLogger(__name__)


class RedisCache:
    """
    Redis-based cache service with Azure Cache for Redis support.
    
    Features:
    - Automatic connection (local vs Azure)
    - TTL-based expiration  
    - Pickle serialization for complex objects
    - JSON for metadata
    - Graceful fallback to in-memory cache
    """

    def __init__(self):
        """Initialize Redis connection"""
        self.redis_client = None
        self.fallback_cache = {}  # In-memory fallback
        self.is_connected = False

        self._connect()

    def _connect(self):
        """Connect to Redis (local or Azure)"""
        try:
            logger.debug(f"🔗 Connecting to Redis at {settings.REDIS_HOST}:{settings.REDIS_PORT} (SSL: {settings.REDIS_SSL})")
            
            if settings.REDIS_HOST == "localhost":
                # Local Redis development
                logger.info("🔗 Connecting to local Redis...")
                self.redis_client = redis.Redis(
                    host=settings.REDIS_HOST,
                    port=settings.REDIS_PORT,
                    db=settings.REDIS_DB,
                    decode_responses=False,  # For pickle data
                    socket_connect_timeout=5,
                    socket_timeout=5
                )
            else:
                # Azure Cache for Redis production
                logger.info(f"🔗 Connecting to Azure Redis: {settings.REDIS_HOST}")
                ssl_params = {}
                if settings.REDIS_SSL:
                    ssl_params = {
                        'ssl': True,
                        'ssl_cert_reqs': ssl.CERT_NONE,  # Azure handles certificates
                        'ssl_check_hostname': False
                    }
                    logger.info("🔐 Using SSL connection")
                else:
                    logger.info("🔓 Using plain connection (no SSL)")

                # Build Redis connection parameters
                redis_params = {
                    'host': settings.REDIS_HOST,
                    'port': settings.REDIS_PORT,
                    'db': settings.REDIS_DB,
                    'decode_responses': False,
                    'socket_connect_timeout': 15,
                    'socket_timeout': 15,
                    'retry_on_timeout': True,
                    'health_check_interval': 30,
                    **ssl_params
                }
                
                # Add credentials if provided
                if settings.REDIS_USERNAME:
                    redis_params['username'] = settings.REDIS_USERNAME
                    logger.debug(f"🔑 Using Redis username: {settings.REDIS_USERNAME}")
                    
                if settings.REDIS_PASSWORD:
                    redis_params['password'] = settings.REDIS_PASSWORD
                    logger.debug("🔐 Using Redis password: [REDACTED]")
                
                self.redis_client = redis.Redis(**redis_params)

            # Test connection
            self.redis_client.ping()
            
            self.is_connected = True
            logger.info(f"✅ Redis connected successfully: {settings.REDIS_HOST}:{settings.REDIS_PORT}")

        except Exception as e:
            import traceback
            logger.error(f"❌ Redis connection failed: {type(e).__name__}: {str(e)}")
            logger.error(f"📍 Full traceback: {traceback.format_exc()}")
            logger.warning("🔄 Using in-memory fallback cache")
            self.is_connected = False

    def _get_key(self, key_type: str, identifier: str) -> str:
        """Generate Redis key with namespace"""
        return f"narada:{key_type}:{identifier}"

    # ==================== CHUNKS CACHING ====================

    def cache_chunks(self, file_hash: str, chunks: List[Dict[str, Any]], ttl: int = None) -> bool:
        """Cache processed chunks with TTL"""
        ttl = ttl or settings.CACHE_TTL_SECONDS
        key = self._get_key("chunks", file_hash)

        try:
            if self.is_connected:
                serialized_chunks = pickle.dumps(chunks)
                self.redis_client.setex(key, ttl, serialized_chunks)
                logger.debug(f"📦 Cached {len(chunks)} chunks for {file_hash} (TTL: {ttl}s)")
                return True
            else:
                # Fallback to in-memory
                self.fallback_cache[key] = {
                    'data': chunks,
                    'expires': datetime.utcnow() + timedelta(seconds=ttl)
                }
                logger.debug(f"📦 Cached {len(chunks)} chunks in memory for {file_hash}")
                return True

        except Exception as e:
            logger.error(f"❌ Failed to cache chunks: {e}")
            return False

    def get_chunks(self, file_hash: str) -> Optional[List[Dict[str, Any]]]:
        """Retrieve cached chunks"""
        key = self._get_key("chunks", file_hash)

        try:
            if self.is_connected:
                data = self.redis_client.get(key)
                if data:
                    chunks = pickle.loads(data)
                    logger.debug(f"📦 Retrieved {len(chunks)} cached chunks for {file_hash}")
                    return chunks
            else:
                # Check fallback cache
                if key in self.fallback_cache:
                    cached = self.fallback_cache[key]
                    if datetime.utcnow() < cached['expires']:
                        chunks = cached['data']
                        logger.debug(f"📦 Retrieved {len(chunks)} cached chunks from memory for {file_hash}")
                        return chunks
                    else:
                        # Expired
                        del self.fallback_cache[key]

            return None

        except Exception as e:
            logger.error(f"❌ Failed to retrieve cached chunks: {e}")
            return None

    # ==================== EMBEDDINGS CACHING ====================

    def cache_embeddings(self, file_hash: str, embeddings: List[List[float]], ttl: int = None) -> bool:
        """Cache generated embeddings with TTL"""
        ttl = ttl or settings.CACHE_TTL_SECONDS
        key = self._get_key("embeddings", file_hash)

        try:
            if self.is_connected:
                serialized_embeddings = pickle.dumps(embeddings)
                self.redis_client.setex(key, ttl, serialized_embeddings)
                logger.debug(f"🔗 Cached {len(embeddings)} embeddings for {file_hash} (TTL: {ttl}s)")
                return True
            else:
                # Fallback to in-memory
                self.fallback_cache[key] = {
                    'data': embeddings,
                    'expires': datetime.utcnow() + timedelta(seconds=ttl)
                }
                logger.debug(f"🔗 Cached {len(embeddings)} embeddings in memory for {file_hash}")
                return True

        except Exception as e:
            logger.error(f"❌ Failed to cache embeddings: {e}")
            return False

    def get_embeddings(self, file_hash: str) -> Optional[List[List[float]]]:
        """Retrieve cached embeddings"""
        key = self._get_key("embeddings", file_hash)

        try:
            if self.is_connected:
                data = self.redis_client.get(key)
                if data:
                    embeddings = pickle.loads(data)
                    logger.debug(f"🔗 Retrieved {len(embeddings)} cached embeddings for {file_hash}")
                    return embeddings
            else:
                # Check fallback cache
                if key in self.fallback_cache:
                    cached = self.fallback_cache[key]
                    if datetime.utcnow() < cached['expires']:
                        embeddings = cached['data']
                        logger.debug(f"🔗 Retrieved {len(embeddings)} cached embeddings from memory for {file_hash}")
                        return embeddings
                    else:
                        # Expired
                        del self.fallback_cache[key]

            return None

        except Exception as e:
            logger.error(f"❌ Failed to retrieve cached embeddings: {e}")
            return None

    # ==================== JOB METADATA CACHING ====================

    def cache_job_metadata(self, job_id: str, metadata: Dict[str, Any], ttl: int = None) -> bool:
        """Cache job metadata as JSON"""
        ttl = ttl or settings.CACHE_TTL_SECONDS
        key = self._get_key("job", job_id)

        try:
            if self.is_connected:
                # Serialize datetime objects to ISO format for JSON
                serializable_metadata = self._prepare_metadata_for_json(metadata)
                json_data = json.dumps(serializable_metadata)
                self.redis_client.setex(key, ttl, json_data)
                logger.debug(f"📋 Cached job metadata for {job_id} (TTL: {ttl}s)")
                return True
            else:
                # Fallback to in-memory
                self.fallback_cache[key] = {
                    'data': metadata,
                    'expires': datetime.utcnow() + timedelta(seconds=ttl)
                }
                logger.debug(f"📋 Cached job metadata in memory for {job_id}")
                return True

        except Exception as e:
            logger.error(f"❌ Failed to cache job metadata: {e}")
            return False

    def get_job_metadata(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve cached job metadata"""
        key = self._get_key("job", job_id)

        try:
            if self.is_connected:
                data = self.redis_client.get(key)
                if data:
                    metadata = json.loads(data.decode('utf-8'))
                    logger.debug(f"📋 Retrieved cached job metadata for {job_id}")
                    return metadata
            else:
                # Check fallback cache
                if key in self.fallback_cache:
                    cached = self.fallback_cache[key]
                    if datetime.utcnow() < cached['expires']:
                        metadata = cached['data']
                        logger.debug(f"📋 Retrieved cached job metadata from memory for {job_id}")
                        return metadata
                    else:
                        # Expired
                        del self.fallback_cache[key]

            return None

        except Exception as e:
            logger.error(f"❌ Failed to retrieve cached job metadata: {e}")
            return None

    # ==================== UTILITY METHODS ====================

    def _prepare_metadata_for_json(self, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare metadata for JSON serialization (handle datetime objects)"""
        serializable = {}
        for key, value in metadata.items():
            if isinstance(value, datetime):
                serializable[key] = value.isoformat()
            elif isinstance(value, (list, dict, str, int, float, bool)) or value is None:
                serializable[key] = value
            else:
                # Convert other objects to string
                serializable[key] = str(value)
        return serializable

    def clear_cache(self, pattern: str = None) -> int:
        """Clear cache entries matching pattern"""
        try:
            if self.is_connected:
                if pattern:
                    keys = self.redis_client.keys(f"narada:{pattern}:*")
                else:
                    keys = self.redis_client.keys("narada:*")

                if keys:
                    deleted = self.redis_client.delete(*keys)
                    logger.info(f"🧹 Deleted {deleted} cache entries")
                    return deleted
                return 0
            else:
                # Clear in-memory fallback
                if pattern:
                    to_delete = [k for k in self.fallback_cache.keys() if pattern in k]
                else:
                    to_delete = list(self.fallback_cache.keys())

                for key in to_delete:
                    del self.fallback_cache[key]

                logger.info(f"🧹 Deleted {len(to_delete)} in-memory cache entries")
                return len(to_delete)

        except Exception as e:
            logger.error(f"❌ Failed to clear cache: {e}")
            return 0

    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        try:
            if self.is_connected:
                info = self.redis_client.info()
                keys = len(self.redis_client.keys("narada:*"))

                return {
                    "type": "redis",
                    "connected": True,
                    "host": settings.REDIS_HOST,
                    "port": settings.REDIS_PORT,
                    "ssl": settings.REDIS_SSL,
                    "narada_keys": keys,
                    "memory_usage": info.get('used_memory_human', 'N/A'),
                    "connections": info.get('connected_clients', 0)
                }
            else:
                return {
                    "type": "in_memory_fallback",
                    "connected": False,
                    "narada_keys": len(self.fallback_cache),
                    "memory_usage": "N/A"
                }

        except Exception as e:
            logger.error(f"❌ Failed to get cache stats: {e}")
            return {"type": "error", "connected": False, "error": str(e)}


# Global cache instance
_cache_instance = None


def get_redis_cache() -> RedisCache:
    """Get global Redis cache instance (singleton)"""
    global _cache_instance
    if _cache_instance is None:
        _cache_instance = RedisCache()
    return _cache_instance
