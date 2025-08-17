"""
Translation Cache Manager - Single Responsibility Principle.
Handles only caching logic for translations.
"""
import logging
import time
from typing import Optional, Dict, Any
from collections import OrderedDict

from app.domain.interfaces.translation_interfaces import ICacheManager, Language
from app.domain.config.cross_lingual_config import CacheConfiguration

logger = logging.getLogger(__name__)


class InMemoryTranslationCache(ICacheManager):
    """
    In-memory LRU cache for translation results.
    Implements Single Responsibility Principle - only handles caching.
    """

    def __init__(self, config: CacheConfiguration = CacheConfiguration()):
        """
        Initialize the translation cache.
        
        Args:
            config: Cache configuration with size and TTL settings
        """
        self.config = config
        self._cache: OrderedDict[str, Dict[str, Any]] = OrderedDict()
        self._max_size = config.max_size
        self._default_ttl = config.default_ttl
        
        logger.info(f"✅ InMemoryTranslationCache initialized (max_size: {self._max_size}, ttl: {self._default_ttl}s)")

    def get(self, key: str) -> Optional[str]:
        """
        Get a cached translation if it exists and is not expired.
        
        Args:
            key: The cache key
            
        Returns:
            The cached translation or None if not found/expired
        """
        if key not in self._cache:
            logger.debug(f"Cache miss for key: {self._truncate_key(key)}")
            return None

        entry = self._cache[key]
        
        # Check if entry has expired
        if self._is_expired(entry):
            logger.debug(f"Cache entry expired for key: {self._truncate_key(key)}")
            del self._cache[key]
            return None

        # Move to end (LRU update)
        self._cache.move_to_end(key)
        
        logger.debug(f"Cache hit for key: {self._truncate_key(key)}")
        return entry['value']

    def set(self, key: str, value: str, ttl: Optional[int] = None) -> None:
        """
        Store a translation in the cache.
        
        Args:
            key: The cache key
            value: The translation to cache
            ttl: Time to live in seconds (uses default if None)
        """
        if ttl is None:
            ttl = self._default_ttl

        # Remove oldest entries if at capacity
        while len(self._cache) >= self._max_size:
            oldest_key = next(iter(self._cache))
            removed_entry = self._cache.pop(oldest_key)
            logger.debug(f"Evicted cache entry: {self._truncate_key(oldest_key)}")

        # Add new entry
        self._cache[key] = {
            'value': value,
            'timestamp': time.time(),
            'ttl': ttl
        }
        
        logger.debug(f"Cached translation for key: {self._truncate_key(key)}")

    def clear(self) -> None:
        """Clear all cached translations."""
        entries_count = len(self._cache)
        self._cache.clear()
        logger.info(f"Cleared {entries_count} cache entries")

    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics for monitoring."""
        current_time = time.time()
        expired_count = sum(
            1 for entry in self._cache.values() 
            if self._is_expired(entry, current_time)
        )
        
        return {
            'total_entries': len(self._cache),
            'expired_entries': expired_count,
            'valid_entries': len(self._cache) - expired_count,
            'max_size': self._max_size,
            'fill_percentage': (len(self._cache) / self._max_size) * 100
        }

    def cleanup_expired(self) -> int:
        """Remove all expired entries and return the count of removed entries."""
        current_time = time.time()
        expired_keys = [
            key for key, entry in self._cache.items()
            if self._is_expired(entry, current_time)
        ]
        
        for key in expired_keys:
            del self._cache[key]
        
        if expired_keys:
            logger.info(f"Cleaned up {len(expired_keys)} expired cache entries")
        
        return len(expired_keys)

    def create_cache_key(self, text: str, target_language: Language, context: Optional[str] = None) -> str:
        """
        Create a standardized cache key for a translation request.
        
        Args:
            text: The text to translate
            target_language: The target language
            context: Optional context for the translation
            
        Returns:
            A standardized cache key
        """
        # Use hash for consistent key length and avoid special characters
        text_hash = hash(text.strip().lower())
        context_part = f"_{hash(context)}" if context else ""
        
        return f"{target_language.value}:{text_hash}{context_part}"

    def _is_expired(self, entry: Dict[str, Any], current_time: Optional[float] = None) -> bool:
        """Check if a cache entry is expired."""
        if current_time is None:
            current_time = time.time()
        
        return (current_time - entry['timestamp']) > entry['ttl']

    def _truncate_key(self, key: str, max_length: int = 50) -> str:
        """Truncate key for logging purposes."""
        return key[:max_length] + "..." if len(key) > max_length else key
