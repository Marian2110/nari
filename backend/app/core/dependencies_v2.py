"""
V2 Dependencies - Dependency injection for V2 services
"""
import logging
from functools import lru_cache

import redis
from fastapi import Depends
from redis import Redis

from app.application.services.llm.openai_service import OpenAIService
from app.application.services.personas_service import PersonasService
from app.application.services.rag_service_v2 import RAGServiceV2
from app.application.services.v2.chat_orchestrator_v2 import ChatOrchestratorV2
from app.application.services.v2.input_moderation_service import InputModerationService
from app.application.services.v2.language_detection_v2 import LanguageDetectionV2Service
from app.application.services.v2.translation_service_v2 import AzureTranslationServiceV2, TargetLanguage
from app.core.config import settings
from app.core.dependencies import get_document_query_service, get_openai_service, get_personas_service

logger = logging.getLogger(__name__)


@lru_cache()
def get_input_moderation_service() -> InputModerationService:
    """Get input moderation service with Azure moderation"""
    return InputModerationService(timeout_seconds=5.0)


@lru_cache()
def get_language_detection_v2_service() -> LanguageDetectionV2Service:
    """Get V2 language detection service with FastText"""
    return LanguageDetectionV2Service(models_dir="models")


@lru_cache()
def get_translation_service_v2() -> AzureTranslationServiceV2:
    """Get V2 Azure translation service"""
    # Map PRIMARY_LANGUAGE setting to TargetLanguage enum
    target_lang = TargetLanguage.ENGLISH if settings.PRIMARY_LANGUAGE.lower() == 'en' else TargetLanguage.ROMANIAN

    return AzureTranslationServiceV2(
        translator_key=settings.AZURE_TRANSLATOR_KEY,
        translator_endpoint=settings.AZURE_TRANSLATOR_ENDPOINT,
        translator_region=settings.AZURE_TRANSLATOR_REGION,
        target_language=target_lang
    )


@lru_cache(maxsize=None)
def get_redis_client() -> Redis | None:
    """Provides a singleton instance of Redis client with proper configuration."""
    try:
        logger.debug("Creating singleton Redis client instance")
        client = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            password=settings.REDIS_PASSWORD,
            ssl=settings.REDIS_SSL,
            db=settings.REDIS_DB,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5,
            retry_on_timeout=True,
            health_check_interval=30
        )

        # Test connection
        client.ping()
        logger.info(f"Redis client connected successfully to {settings.REDIS_HOST}:{settings.REDIS_PORT}")
        return client

    except Exception as e:
        logger.error(f"❌ Failed to connect to Redis: {e}")
        logger.warning("Redis cache will be disabled")
        return None


@lru_cache(maxsize=None)
def get_rag_service_v2() -> RAGServiceV2:
    """Provides a singleton instance of RAGServiceV2 with proper dependency injection."""
    logger.debug("Creating singleton RAGServiceV2 instance")
    query_service = get_document_query_service()
    redis_client = get_redis_client()
    return RAGServiceV2(query_service=query_service, redis_client=redis_client)


@lru_cache()
def get_chat_orchestrator_v2(
        moderation_service: InputModerationService = Depends(get_input_moderation_service),
        language_service: LanguageDetectionV2Service = Depends(get_language_detection_v2_service),
        translation_service: AzureTranslationServiceV2 = Depends(get_translation_service_v2),
        openai_service: OpenAIService = Depends(get_openai_service),
        personas_service: PersonasService = Depends(get_personas_service),
        rag_service: RAGServiceV2 = Depends(get_rag_service_v2)
) -> ChatOrchestratorV2:
    """Get main V2 chat orchestrator"""
    return ChatOrchestratorV2(
        moderation_service=moderation_service,
        language_service=language_service,
        translation_service=translation_service,
        openai_service=openai_service,
        personas_service=personas_service,
        rag_service=rag_service
    )
