"""
Redis Processing Cache - Single responsibility for caching processing results
"""

import logging
from typing import List, Dict, Any, Optional

from app.application.interfaces.job_processing_interfaces import IProcessingCache
from app.infrastructure.cache.redis_cache_service import get_redis_cache

logger = logging.getLogger(__name__)


class RedisProcessingCache(IProcessingCache):
    """
    Redis-based processing cache implementation.
    
    Single Responsibility: Cache processed chunks and embeddings using Redis.
    No dependencies on job management or queue operations.
    """
    
    def __init__(self, redis_cache=None, default_ttl: int = 3600):
        """
        Initialize Redis processing cache.
        
        Args:
            redis_cache: Redis cache service (optional, will create if not provided)
            default_ttl: Default time-to-live for cached items in seconds
        """
        self.redis_cache = redis_cache or get_redis_cache()
        self.default_ttl = default_ttl
        self.chunks_prefix = "cache:chunks:"
        self.embeddings_prefix = "cache:embeddings:"
        self.metadata_prefix = "cache:metadata:"
        
        logger.info(f"✅ RedisProcessingCache initialized (TTL: {default_ttl}s)")
    
    def cache_chunks(self, file_hash: str, chunks: List[Dict[str, Any]]) -> None:
        """
        Cache processed chunks.
        
        Args:
            file_hash: File hash as cache key
            chunks: Processed document chunks
        """
        try:
            cache_key = f"{self.chunks_prefix}{file_hash}"
            
            # Cache chunks with TTL
            self.redis_cache.cache_chunks(file_hash, chunks)
            
            # Store metadata about cached chunks
            metadata = {
                "chunk_count": len(chunks),
                "total_content_length": sum(len(chunk.get("page_content", "")) for chunk in chunks),
                "content_types": list(set(chunk.get("metadata", {}).get("content_type", "text") for chunk in chunks))
            }
            
            metadata_key = f"{self.metadata_prefix}chunks:{file_hash}"
            self.redis_cache.redis_client.setex(
                metadata_key, 
                self.default_ttl, 
                str(metadata)
            )
            
            logger.info(f"💾 Cached {len(chunks)} chunks for file hash {file_hash[:8]}...")
            
        except Exception as e:
            logger.error(f"❌ Failed to cache chunks for {file_hash[:8]}...: {e}")
            raise
    
    def get_cached_chunks(self, file_hash: str) -> Optional[List[Dict[str, Any]]]:
        """
        Get cached chunks.
        
        Args:
            file_hash: File hash as cache key
            
        Returns:
            Cached chunks or None if not found
        """
        try:
            chunks = self.redis_cache.get_chunks(file_hash)
            
            if chunks:
                logger.debug(f"📖 Retrieved {len(chunks)} cached chunks for {file_hash[:8]}...")
                return chunks
            else:
                logger.debug(f"🔍 No cached chunks found for {file_hash[:8]}...")
                return None
                
        except Exception as e:
            logger.error(f"❌ Failed to get cached chunks for {file_hash[:8]}...: {e}")
            return None
    
    def cache_embeddings(self, file_hash: str, embeddings: List[List[float]]) -> None:
        """
        Cache generated embeddings.
        
        Args:
            file_hash: File hash as cache key
            embeddings: Generated embeddings
        """
        try:
            # Cache embeddings with TTL
            self.redis_cache.cache_embeddings(file_hash, embeddings)
            
            # Store metadata about cached embeddings
            metadata = {
                "embedding_count": len(embeddings),
                "embedding_dimensions": len(embeddings[0]) if embeddings and embeddings[0] else 0,
                "total_size_bytes": sum(len(embedding) * 8 for embedding in embeddings)  # Approximate size
            }
            
            metadata_key = f"{self.metadata_prefix}embeddings:{file_hash}"
            self.redis_cache.redis_client.setex(
                metadata_key, 
                self.default_ttl, 
                str(metadata)
            )
            
            logger.info(f"💾 Cached {len(embeddings)} embeddings for file hash {file_hash[:8]}...")
            
        except Exception as e:
            logger.error(f"❌ Failed to cache embeddings for {file_hash[:8]}...: {e}")
            raise
    
    def get_cached_embeddings(self, file_hash: str) -> Optional[List[List[float]]]:
        """
        Get cached embeddings.
        
        Args:
            file_hash: File hash as cache key
            
        Returns:
            Cached embeddings or None if not found
        """
        try:
            embeddings = self.redis_cache.get_embeddings(file_hash)
            
            if embeddings:
                logger.debug(f"📖 Retrieved {len(embeddings)} cached embeddings for {file_hash[:8]}...")
                return embeddings
            else:
                logger.debug(f"🔍 No cached embeddings found for {file_hash[:8]}...")
                return None
                
        except Exception as e:
            logger.error(f"❌ Failed to get cached embeddings for {file_hash[:8]}...: {e}")
            return None
    
    def clear_cache(self, file_hash: str) -> None:
        """
        Clear cache for specific file.
        
        Args:
            file_hash: File hash to clear
        """
        try:
            keys_to_delete = [
                f"{self.chunks_prefix}{file_hash}",
                f"{self.embeddings_prefix}{file_hash}",
                f"{self.metadata_prefix}chunks:{file_hash}",
                f"{self.metadata_prefix}embeddings:{file_hash}"
            ]
            
            deleted_count = 0
            for key in keys_to_delete:
                if self.redis_cache.redis_client.delete(key):
                    deleted_count += 1
            
            logger.info(f"🧹 Cleared cache for {file_hash[:8]}... ({deleted_count} keys deleted)")
            
        except Exception as e:
            logger.error(f"❌ Failed to clear cache for {file_hash[:8]}...: {e}")
            raise
    
    def is_cached(self, file_hash: str, cache_type: str = "both") -> Dict[str, bool]:
        """
        Check if data is cached for a file.
        
        Args:
            file_hash: File hash to check
            cache_type: Type of cache to check ("chunks", "embeddings", or "both")
            
        Returns:
            Dictionary with cache status
        """
        try:
            status = {}
            
            if cache_type in ["chunks", "both"]:
                chunks_key = f"{self.chunks_prefix}{file_hash}"
                status["chunks"] = self.redis_cache.redis_client.exists(chunks_key) > 0
            
            if cache_type in ["embeddings", "both"]:
                embeddings_key = f"{self.embeddings_prefix}{file_hash}"
                status["embeddings"] = self.redis_cache.redis_client.exists(embeddings_key) > 0
            
            return status
            
        except Exception as e:
            logger.error(f"❌ Failed to check cache status for {file_hash[:8]}...: {e}")
            return {"chunks": False, "embeddings": False}
    
    def get_cache_statistics(self) -> Dict[str, Any]:
        """
        Get cache statistics (optimized - no full key scanning).
        
        Returns:
            Dictionary with cache statistics
        """
        try:
            redis_info = self.redis_cache.redis_client.info()
            
            # Skip the expensive scan_iter operation for large key counts
            # Instead, return basic Redis info and note about key scanning
            stats = {
                "cached_chunks_count": "Use Redis CLI: EVAL \"return #redis.call('keys', ARGV[1])\" 0 narada:cache:chunks:*",
                "cached_embeddings_count": "Use Redis CLI: EVAL \"return #redis.call('keys', ARGV[1])\" 0 narada:cache:embeddings:*",
                "redis_memory_used": redis_info.get("used_memory_human", "unknown"),
                "redis_connected_clients": redis_info.get("connected_clients", 0),
                "redis_total_keys": redis_info.get("db0", {}).get("keys", "unknown") if "db0" in redis_info else "unknown",
                "default_ttl_seconds": self.default_ttl,
                "cache_hit_info": "Key scanning disabled for performance - use Redis CLI for detailed counts",
                "performance_note": "Key counting disabled to prevent admin dashboard timeouts"
            }
            
            logger.debug(f"📊 Cache statistics (optimized): memory={stats['redis_memory_used']}, clients={stats['redis_connected_clients']}")
            return stats
            
        except Exception as e:
            logger.error(f"❌ Failed to get cache statistics: {e}")
            return {"error": str(e)}
    
    def clear_expired_cache(self) -> int:
        """
        Clear expired cache entries (Redis handles TTL automatically, but this can force cleanup).
        
        Returns:
            Number of expired entries found (Redis handles expiration automatically)
        """
        try:
            # Redis handles TTL expiration automatically, but we can get info about it
            redis_info = self.redis_cache.redis_client.info()
            expired_keys = redis_info.get("expired_keys", 0)
            
            logger.info(f"ℹ️ Redis has automatically expired {expired_keys} keys since startup")
            return expired_keys
            
        except Exception as e:
            logger.error(f"❌ Failed to get expiration info: {e}")
            return 0
    
    def extend_cache_ttl(self, file_hash: str, additional_seconds: int) -> bool:
        """
        Extend TTL for cached items.
        
        Args:
            file_hash: File hash for items to extend
            additional_seconds: Additional seconds to add to TTL
            
        Returns:
            True if TTL was extended successfully
        """
        try:
            keys_to_extend = [
                f"{self.chunks_prefix}{file_hash}",
                f"{self.embeddings_prefix}{file_hash}",
                f"{self.metadata_prefix}chunks:{file_hash}",
                f"{self.metadata_prefix}embeddings:{file_hash}"
            ]
            
            extended_count = 0
            for key in keys_to_extend:
                current_ttl = self.redis_cache.redis_client.ttl(key)
                if current_ttl > 0:  # Key exists and has TTL
                    new_ttl = current_ttl + additional_seconds
                    if self.redis_cache.redis_client.expire(key, new_ttl):
                        extended_count += 1
            
            logger.info(f"⏰ Extended TTL for {file_hash[:8]}... ({extended_count} keys extended by {additional_seconds}s)")
            return extended_count > 0
            
        except Exception as e:
            logger.error(f"❌ Failed to extend TTL for {file_hash[:8]}...: {e}")
            return False
