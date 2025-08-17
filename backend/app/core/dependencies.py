"""Dependency injection for services"""
import logging
from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.application.services.document_processing_service import DocumentProcessingService, create_document_service
from app.application.services.personas_service import PersonasService
from app.infrastructure.llm.openai_service import OpenAIService
from app.application.services.rag_service import RAGService
from app.infrastructure.storage.blob_sync_service import BlobSyncService
from app.application.services.resilient_document_service import ResilientDocumentService
from app.application.services.document_query_service import DocumentQueryService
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
    return OpenAIService()


@lru_cache(maxsize=None)
def get_postgres_vector_store() -> PostgresVectorStore:
    """Provides a singleton instance of PostgresVectorStore with shared database engine."""
    logger.info("✅ Creating singleton PostgresVectorStore instance")
    return PostgresVectorStore()


def get_blob_sync_service(
        doc_service: DocumentProcessingService = Depends(get_document_service)
) -> BlobSyncService:
    """Provides an instance of BlobSyncService, injecting DocumentProcessingService."""
    return BlobSyncService(document_service=doc_service)


def get_resilient_document_service(
    base_service: DocumentProcessingService = Depends(get_document_service)
) -> ResilientDocumentService:
    """Provides an instance of ResilientDocumentService with injected base service
    
    Note: This is not cached as it wraps the cached base service
    and has state for processing jobs that shouldn't be shared across requests.
    Used only for document upload and processing operations.
    """
    return ResilientDocumentService(base_service=base_service)


@lru_cache(maxsize=None)
def get_document_query_service() -> DocumentQueryService:
    """Provides a singleton instance of DocumentQueryService for lightweight operations
    
    This service is optimized for read operations like search, list, delete, statistics
    without the overhead of resilient processing infrastructure.
    """
    logger.info("🔧 Creating singleton DocumentQueryService instance")
    vector_store = get_postgres_vector_store()
    base_service = get_document_service()
    return DocumentQueryService(vector_store=vector_store, base_service=base_service)


@lru_cache(maxsize=None)
def get_rag_service() -> RAGService:
    """Provides a singleton instance of RAGService with proper dependency injection."""
    logger.info("🤖 Creating singleton RAGService instance")
    doc_service = get_document_service()
    query_service = get_document_query_service()
    return RAGService(document_service=doc_service, query_service=query_service)

# ===== TYPE ANNOTATIONS FOR DEPENDENCY INJECTION =====

PostgresVectorStoreDep = Annotated[PostgresVectorStore, Depends(get_postgres_vector_store)]
DocumentProcessingServiceDep = Annotated[DocumentProcessingService, Depends(get_document_service)]
BlobSyncServiceDep = Annotated[BlobSyncService, Depends(get_blob_sync_service)]
ResilientDocumentServiceDep = Annotated[ResilientDocumentService, Depends(get_resilient_document_service)]
DocumentQueryServiceDep = Annotated[DocumentQueryService, Depends(get_document_query_service)]
