"""Dependency injection for services"""
import logging
from functools import lru_cache
from typing import Annotated, Optional

import redis
from fastapi import Depends

from app.application.services.chat_orchestrator import ChatOrchestrator
from app.application.services.chat_database_operations import ChatDatabaseOperations
from app.application.services.document_processing_service import DocumentProcessingService, create_document_service
from app.application.services.document_query_service import DocumentQueryService
from app.application.services.document_translation_service import (
    DocumentTranslationService,
    DocumentTranslationConfig
)
from app.application.services.enhanced_document_processing_service import EnhancedDocumentProcessingService
from app.application.services.job_processing.job_processing_factory import JobProcessingFactory
from app.application.services.language_detection import LanguageDetectionService
from app.application.services.llm.azure_openai_llm_service import AzureOpenAILLMService
from app.application.services.llm.openai_service import OpenAIService
from app.application.services.personas_service import PersonasService
from app.application.services.rag_service import RAGService
from app.application.services.resilient_document_service import ResilientDocumentService
from app.application.services.translation_service import AzureTranslationService, TargetLanguage
from app.application.services.v2.input_moderation_service import InputModerationService
from app.core.config import settings
from app.infrastructure.database.postgres_vector_service import PostgresVectorStore

logger = logging.getLogger(__name__)


@lru_cache(maxsize=None)
def get_document_service() -> DocumentProcessingService:
    """Provides a singleton instance of DocumentProcessingService with injected vector store."""
    service = create_document_service()
    # Inject singleton vector store
    vector_store = get_postgres_vector_store()
    service.set_vector_store(vector_store)
    return service


@lru_cache(maxsize=None)
def get_personas_service() -> PersonasService:
    """Provides a singleton instance of PersonasService."""
    return PersonasService()


@lru_cache(maxsize=None)
def get_openai_service() -> OpenAIService:
    """Provides a singleton instance of OpenAIService."""
    logger.debug("Creating OpenAIService with AzureOpenAILLMService")
    llm_service = AzureOpenAILLMService()
    return OpenAIService(llm_service)


@lru_cache(maxsize=None)
def get_postgres_vector_store() -> PostgresVectorStore:
    """Provides a singleton instance of PostgresVectorStore with shared database engine."""
    logger.debug("Creating singleton PostgresVectorStore instance")
    return PostgresVectorStore()


# ===== Caching and external deps (Redis, Moderation, Language, Translation, RAG) =====

@lru_cache(maxsize=None)
def get_redis_client() -> Optional[redis.Redis]:
    """Provides a singleton instance of Redis client with proper configuration."""
    try:
        logger.debug("Creating singleton Redis client instance")
        client = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            password=settings.REDIS_PASSWORD or None,
            ssl=settings.REDIS_SSL,
            db=settings.REDIS_DB,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5,
            retry_on_timeout=True,
            health_check_interval=30,
        )
        client.ping()
        logger.info("Redis client connected successfully")
        return client
    except Exception as e:
        logger.error(f"Failed to connect to Redis: {e}")
        logger.warning("Redis cache will be disabled")
        return None


@lru_cache()
def get_input_moderation_service() -> InputModerationService:
    """Get input moderation service with Azure moderation and Redis caching"""
    redis_client = get_redis_client()
    return InputModerationService(
        timeout_seconds=settings.CONTENT_SAFETY_TIMEOUT,
        redis_client=redis_client,
    )


@lru_cache()
def get_language_detection_service() -> LanguageDetectionService:
    return LanguageDetectionService(models_dir="models")


@lru_cache()
def get_translation_service() -> AzureTranslationService:
    target_lang = TargetLanguage.ENGLISH if settings.PRIMARY_LANGUAGE.lower() == 'en' else TargetLanguage.ROMANIAN
    return AzureTranslationService(
        translator_key=settings.AZURE_TRANSLATOR_KEY,
        translator_endpoint=settings.AZURE_TRANSLATOR_ENDPOINT,
        translator_region=settings.AZURE_TRANSLATOR_REGION,
        target_language=target_lang,
    )


@lru_cache(maxsize=None)
def get_rag_service() -> RAGService:
    logger.debug("Creating singleton RAGService instance")
    query_service = get_document_query_service()
    redis_client = get_redis_client()
    return RAGService(query_service=query_service, redis_client=redis_client)


@lru_cache(maxsize=None)
def get_chat_database_operations() -> ChatDatabaseOperations:
    """Provides ChatDatabaseOperations service for efficient database operations."""
    logger.debug("Creating singleton ChatDatabaseOperations instance")
    return ChatDatabaseOperations()


@lru_cache()
def get_chat_orchestrator(
        language_service: LanguageDetectionService = Depends(get_language_detection_service),
        translation_service: AzureTranslationService = Depends(get_translation_service),
        openai_service: OpenAIService = Depends(get_openai_service),
        personas_service: PersonasService = Depends(get_personas_service),
        rag_service: RAGService = Depends(get_rag_service),
) -> ChatOrchestrator:
    return ChatOrchestrator(
        language_service=language_service,
        translation_service=translation_service,
        openai_service=openai_service,
        personas_service=personas_service,
        rag_service=rag_service,
    )


@lru_cache(maxsize=None)
def get_job_processing_factory() -> JobProcessingFactory:
    logger.debug("Creating singleton JobProcessingFactory instance")

    # Configure factory with settings
    config = {
        'redis': {
            'host': settings.REDIS_HOST,
            'port': settings.REDIS_PORT,
            'db': settings.REDIS_DB,
            'password': settings.REDIS_PASSWORD,
        },
        'cache': {
            'ttl_seconds': 86400 * 7,  # 7 days
        },
        'queue': {
            'data_dir': settings.JOBS_DATA_DIR,
        }
    }

    return JobProcessingFactory(config)


def get_resilient_document_service(
        base_service: DocumentProcessingService = Depends(get_document_service),
        factory: JobProcessingFactory = Depends(get_job_processing_factory)
) -> ResilientDocumentService:
    """Provides an instance of ResilientDocumentServicE.

    Note: This is not cached as it wraps the cached base service
    and has state for processing jobs that shouldn't be shared across requests.
    Uses singleton JobProcessingFactory with proper dependency injection.
    Used only for document upload and processing operations.
    """
    return ResilientDocumentService(base_service=base_service, factory=factory)


@lru_cache(maxsize=None)
def get_document_query_service() -> DocumentQueryService:
    logger.debug("Creating singleton DocumentQueryService instance")
    vector_store = get_postgres_vector_store()
    base_service = get_document_service()
    return DocumentQueryService(vector_store=vector_store, base_service=base_service)


# ===== Document Translation Dependencies =====

@lru_cache()
def get_translation_config() -> DocumentTranslationConfig:
    """
    Create document translation configuration from settings

    Returns:
        DocumentTranslationConfig
    """
    return DocumentTranslationConfig(
        enabled=settings.DOCUMENT_TRANSLATION_ENABLED,
        target_language=settings.PRIMARY_LANGUAGE,
        auto_detect_source=True,
        source_language_override=None,
        translate_image_text=False,
        cleanup_after_processing=True,
        translation_timeout=settings.DOCUMENT_TRANSLATION_TIMEOUT
    )


def get_document_translation_service(
        resilient_service: ResilientDocumentService = Depends(get_resilient_document_service)
) -> DocumentTranslationService:
    """
    Get configured Document Translation Service

    Args:
        resilient_service: Base ResilientDocumentService with blob storage

    Returns:
        Configured DocumentTranslationService
    """
    # Extract blob storage service from resilient service
    blob_storage_service = getattr(resilient_service.base_service, "blob_storage", None)

    # Get configuration
    config = get_translation_config()

    # Create translation service
    translation_service = DocumentTranslationService(
        blob_storage_service=blob_storage_service,
        config=config
    )

    # Log service status
    if translation_service.is_translation_enabled():
        logger.info("Document Translation Service enabled and configured")
    else:
        logger.warning("Document Translation Service not enabled or properly configured")

    return translation_service


def get_enhanced_document_service(
        resilient_service: ResilientDocumentService = Depends(get_resilient_document_service),
        translation_service: DocumentTranslationService = Depends(get_document_translation_service),
) -> EnhancedDocumentProcessingService:
    """
    Get Enhanced Document Service with translation integration

    Args:
        resilient_service: Base ResilientDocumentService
        translation_service: DocumentTranslationService

    Returns:
        EnhancedDocumentProcessingService with translation support
    """
    # Get base processing service
    base_document_service = resilient_service.base_service

    language_detector = None

    # Create enhanced service
    return EnhancedDocumentProcessingService(
        base_document_service=base_document_service,
        translation_service=translation_service,
        language_detector=language_detector
    )


# ===== TYPE ANNOTATIONS FOR DEPENDENCY INJECTION =====

PostgresVectorStoreDep = Annotated[PostgresVectorStore, Depends(get_postgres_vector_store)]
DocumentProcessingServiceDep = Annotated[DocumentProcessingService, Depends(get_document_service)]
JobProcessingFactoryDep = Annotated[JobProcessingFactory, Depends(get_job_processing_factory)]
ResilientDocumentServiceDep = Annotated[ResilientDocumentService, Depends(get_resilient_document_service)]
DocumentQueryServiceDep = Annotated[DocumentQueryService, Depends(get_document_query_service)]
DocumentTranslationServiceDep = Annotated[DocumentTranslationService, Depends(get_document_translation_service)]
EnhancedDocumentServiceDep = Annotated[EnhancedDocumentProcessingService, Depends(get_enhanced_document_service)]
