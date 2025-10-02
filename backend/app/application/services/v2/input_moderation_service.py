import asyncio
import hashlib
import logging
import json
import time
from typing import Optional
from app.infrastructure.moderation.azure_content_safety import AzureContentSafetyService, ContentSafetyResult

logger = logging.getLogger(__name__)

class InputModerationService:
    """
    Input moderation service using Azure AI Content Safety with optimized caching and threading
    """
    
    def __init__(self, timeout_seconds: float = None, redis_client=None):
        self.content_safety = AzureContentSafetyService()
        self.timeout = timeout_seconds or 2.0  # Reduced from 3.0s to 2.0s for speed
        self.redis_client = redis_client
        self.cache_ttl = 7200  # Increased from 1 hour to 2 hours
        
        # Cache statistics
        self.cache_hits = 0
        self.cache_misses = 0
        self.api_calls = 0
        
        logger.info("Input Moderation Service V2 initialized with Azure Content Safety")
    
    
    
    def _get_cache_key(self, message: str) -> str:
        """Generate enhanced cache key for message with content hash"""
        # Normalize message for better cache hits
        normalized = ' '.join(message.strip().lower().split())
        
        # Use full content hash for better cache discrimination
        content_hash = hashlib.sha256(normalized.encode()).hexdigest()
        
        # Include message length to avoid hash collisions
        return f"moderation_v3:{content_hash}:{len(normalized)}"
    
    async def _get_cached_result(self, cache_key: str) -> Optional[ContentSafetyResult]:
        """Get cached moderation result with optimized retrieval"""
        if not self.redis_client:
            return None
            
        try:
            start_time = time.time()
            cached_data = await asyncio.to_thread(self.redis_client.get, cache_key)
            cache_time = time.time() - start_time
            
            if cached_data:
                data = json.loads(cached_data)
                self.cache_hits += 1
                logger.debug(f"Moderation cache hit (took {cache_time:.3f}s) for key: {cache_key[:16]}... (stats: {self.cache_hits} hits, {self.cache_misses} misses)")
                return ContentSafetyResult(
                    is_allowed=data['is_allowed'],
                    reason=data['reason'],
                    confidence=data['confidence'],
                    categories=data.get('categories'),
                    category_scores=data.get('category_scores'),
                    severity_levels=data.get('severity_levels')
                )
            else:
                self.cache_misses += 1
                logger.debug(f"Moderation cache miss (took {cache_time:.3f}s) for key: {cache_key[:16]}... (stats: {self.cache_hits} hits, {self.cache_misses} misses)")
        except Exception as e:
            logger.warning(f"Cache read error: {e}")
        return None
    
    async def _cache_result(self, cache_key: str, result: ContentSafetyResult):
        """Cache moderation result"""
        if not self.redis_client:
            return
            
        try:
            data = {
                'is_allowed': result.is_allowed,
                'reason': result.reason,
                'confidence': result.confidence,
                'categories': result.categories,
                'category_scores': result.category_scores,
                'severity_levels': result.severity_levels
            }
            await asyncio.to_thread(
                self.redis_client.setex, 
                cache_key, 
                self.cache_ttl, 
                json.dumps(data)
            )
            logger.debug(f"Cached moderation result for key: {cache_key[:16]}...")
        except Exception as e:
            logger.warning(f"Cache write error: {e}")

    async def validate_input_async(self, message: str) -> ContentSafetyResult:
        """
        Validate input using Azure AI Content Safety with timeout and caching
        """
        if not message:
            return ContentSafetyResult(
                is_allowed=False,
                reason="Mesajul nu poate fi gol",
                confidence=1.0
            )
        
        if len(message) > 10000:  # Azure Content Safety limit
            return ContentSafetyResult(
                is_allowed=False,
                reason="Mesajul este prea lung. Te rog să-l scurtezi.",
                confidence=1.0
            )
        
        # Check cache first
        cache_key = self._get_cache_key(message)
        cached_result = await self._get_cached_result(cache_key)
        if cached_result:
            return cached_result
        
        try:
            # Direct async call - avoid ThreadPoolExecutor overhead
            start_time = time.time()
            self.api_calls += 1
            
            # Call Azure Content Safety directly with timeout
            moderation_result = await asyncio.wait_for(
                self.content_safety.moderate_content_async(message),
                timeout=self.timeout
            )
            api_time = time.time() - start_time

            # Cache the result
            await self._cache_result(cache_key, moderation_result)

            # Enhanced diagnostic logging with cache stats
            cache_rate = (self.cache_hits / (self.cache_hits + self.cache_misses)) * 100 if (self.cache_hits + self.cache_misses) > 0 else 0
            logger.info(f"Moderation API call completed in {api_time:.3f}s (timeout: {self.timeout}s, cache rate: {cache_rate:.1f}%, API calls: {self.api_calls})")
            if getattr(moderation_result, 'severity_levels', None):
                logger.debug(
                    "Moderation decision detail: allowed=%s reason='%s' severities=%s", 
                    moderation_result.is_allowed,
                    moderation_result.reason,
                    moderation_result.severity_levels
                )
            else:
                logger.debug("Moderation decision: allowed=%s (no severity data)", moderation_result.is_allowed)

            if not moderation_result.is_allowed:
                logger.warning(f"Content blocked: {moderation_result.reason}")
            return moderation_result
            
        except asyncio.TimeoutError:
            logger.warning(f"Content Safety timeout after {self.timeout}s")
            # In case of timeout, allow content but warn (graceful degradation)
            fallback_result = ContentSafetyResult(
                is_allowed=True,
                reason=f"Verificarea conținutului durează prea mult ({self.timeout}s). Continuăm cu prudență.",
                confidence=0.0
            )
            # Cache the fallback result too (shorter TTL)
            cache_key_fallback = f"{cache_key}:timeout"
            await asyncio.to_thread(
                self.redis_client.setex if self.redis_client else lambda *args: None,
                cache_key_fallback,
                300,  # 5 minute cache for timeouts
                json.dumps({
                    'is_allowed': True,
                    'reason': fallback_result.reason,
                    'confidence': 0.0
                })
            )
            return fallback_result
        except Exception as e:
            logger.error(f"Content Safety service error: {str(e)}")
            # In case of error, allow content but warn (graceful degradation)
            return ContentSafetyResult(
                is_allowed=True,
                reason="Serviciul de verificare este temporar indisponibil. Continuăm cu prudență.",
                confidence=0.0
            )
