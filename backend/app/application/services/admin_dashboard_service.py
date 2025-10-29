"""Admin dashboard service for aggregating system statistics"""
import json
import logging
from datetime import datetime, timezone
from typing import Optional

import redis.asyncio as redis

from app.api.endpoints.utils.document_helpers import get_cache_size_async
from app.application.services.document_query_service import DocumentQueryService
from app.application.services.resilient_document_service import ResilientDocumentService
from app.core.config import settings

logger = logging.getLogger(__name__)


class AdminDashboardService:
    """Service for aggregating and caching admin dashboard data"""

    def __init__(
            self,
            document_query_service: DocumentQueryService,
            resilient_document_service: ResilientDocumentService
    ):
        self.document_query_service = document_query_service
        self.resilient_document_service = resilient_document_service

    async def get_cached_stats(self, cache_key: str) -> Optional[dict]:
        """Get cached dashboard statistics from Redis"""
        try:
            # Connect to Redis
            redis_client = redis.Redis(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                password=settings.REDIS_PASSWORD if settings.REDIS_PASSWORD else None,
                ssl=settings.REDIS_SSL,
                db=settings.REDIS_DB,
                decode_responses=True
            )

            cached_data = await redis_client.get(cache_key)
            await redis_client.aclose()

            if cached_data:
                return json.loads(cached_data)
            return None
        except Exception as e:
            logger.warning(f"Redis cache read failed: {e}")
            return None

    async def set_cached_stats(self, cache_key: str, data: dict, ttl_seconds: int = 300):
        """Cache dashboard statistics in Redis with TTL"""
        try:
            # Connect to Redis
            redis_client = redis.Redis(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                password=settings.REDIS_PASSWORD if settings.REDIS_PASSWORD else None,
                ssl=settings.REDIS_SSL,
                db=settings.REDIS_DB,
                decode_responses=True
            )

            await redis_client.setex(cache_key, ttl_seconds, json.dumps(data))
            await redis_client.aclose()

            logger.info(f"Cached dashboard stats with {ttl_seconds}s TTL")
        except Exception as e:
            logger.warning(f"Redis cache write failed: {e}")

    async def get_dashboard_data(self) -> dict:
        """Get comprehensive admin dashboard data"""
        dashboard_data = {}

        # Get processing stats once and reuse
        processing_stats = {}
        try:
            processing_stats = self.resilient_document_service.get_processing_stats()
        except Exception as e:
            logger.warning(f"Failed to get processing stats: {e}")
            processing_stats = {"error": str(e)}

        # 1. Processing Statistics
        try:
            stats_with_features = processing_stats.copy()
            stats_with_features.update({
                "system_status": "operational",
                "resilience_enabled": True,
                "features": {
                    "caching": True,
                    "retry_queue": True,
                    "dead_letter_queue": True,
                    "batch_processing": True
                }
            })
            dashboard_data["processing_stats"] = stats_with_features
        except Exception as e:
            logger.warning(f"Failed to format processing stats: {e}")
            dashboard_data["processing_stats"] = {"error": str(e)}

        # 2. Queue Status
        try:
            queue_count = processing_stats.get("queued_jobs", 0)
            dlq_count = processing_stats.get("dlq_jobs", 0)

            dashboard_data["queue_status"] = {
                "retry_queue_count": queue_count,
                "dead_letter_queue_count": dlq_count,
                "system_health": "healthy" if dlq_count == 0 else "attention_needed"
            }
        except Exception as e:
            logger.warning(f"Failed to get queue status: {e}")
            dashboard_data["queue_status"] = {"error": str(e)}

        # 3. Cache Overview
        try:
            cache_connected = processing_stats.get("cache_connected", False)
            cache_keys = processing_stats.get("cache_keys", 0)
            memory_usage = processing_stats.get("memory_usage", "N/A")

            # Get cache directory info if available (optimized async)
            cache_dir_info = {"path": str(self.resilient_document_service.cache_dir), "size_mb": 0, "file_count": 0}

            if hasattr(self.resilient_document_service, 'cache_dir'):
                try:
                    cache_dir_info = await get_cache_size_async(self.resilient_document_service.cache_dir)
                except Exception as e:
                    logger.debug(f"Cache size calculation skipped: {e}")
                    cache_dir_info = {"path": str(self.resilient_document_service.cache_dir), "size_mb": 0,
                                      "file_count": 0}

            dashboard_data["cache_overview"] = {
                "connected": cache_connected,
                "keys": cache_keys,
                "memory_usage": memory_usage,
                "local_cache": cache_dir_info
            }
        except Exception as e:
            logger.warning(f"Failed to get cache overview: {e}")
            dashboard_data["cache_overview"] = {"error": str(e)}

        # 4. Document Statistics
        try:
            doc_stats = self.document_query_service.get_statistics()
            dashboard_data["document_stats"] = {
                "total_documents": doc_stats.get("total_documents", 0),
                "total_chunks": doc_stats.get("total_chunks", 0),
                "documents_with_tables": doc_stats.get("documents_with_tables", 0),
                "documents_with_formulas": doc_stats.get("documents_with_formulas", 0),
                "content_type_distribution": doc_stats.get("content_type_distribution", {})
            }
        except Exception as e:
            logger.warning(f"Failed to get document stats: {e}")
            dashboard_data["document_stats"] = {"error": str(e)}

        # 5. System Health Summary
        health_score = 100
        health_issues = []

        if dashboard_data.get("queue_status", {}).get("retry_queue_count", 0) > 0:
            health_score -= 10
            health_issues.append(f"Retry queue has {dashboard_data['queue_status']['retry_queue_count']} pending jobs")

        if dashboard_data.get("queue_status", {}).get("dead_letter_queue_count", 0) > 0:
            health_score -= 30
            health_issues.append(
                f"Dead letter queue has {dashboard_data['queue_status']['dead_letter_queue_count']} failed jobs")

        if dashboard_data.get("cache_overview", {}).get("total_size_mb", 0) > 1000:  # > 1GB
            health_score -= 5
            health_issues.append("Cache size is large, consider cleanup")

        dashboard_data["system_health"] = {
            "score": max(0, health_score),
            "status": "healthy" if health_score >= 90 else "warning" if health_score >= 70 else "critical",
            "issues": health_issues
        }

        logger.info(f"Admin dashboard loaded successfully (health: {health_score}%)")

        return dashboard_data

    async def get_dashboard_with_cache(self, cache_key: str = "admin_dashboard_stats",
                                       ttl_seconds: int = 300) -> dict:
        """Get dashboard data with Redis caching"""
        # Check cache first
        cached_result = await self.get_cached_stats(cache_key)
        if cached_result:
            logger.debug("Returning cached admin dashboard data")
            return cached_result

        logger.info("No cache found, generating fresh admin dashboard data")

        # Generate fresh data
        dashboard_data = await self.get_dashboard_data()

        # Prepare response data
        response_data = {
            "dashboard": dashboard_data,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "summary": f"System health: {dashboard_data['system_health']['score']}%, {len(dashboard_data['system_health']['issues'])} issues detected"
        }

        # Cache the result
        await self.set_cached_stats(cache_key, response_data, ttl_seconds=ttl_seconds)

        return response_data
