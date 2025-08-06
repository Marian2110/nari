"""Dependency injection for services"""
from functools import lru_cache
from app.services.document_service import DocumentProcessingService
from app.services.personas_service import PersonasService
from app.services.openai_service import OpenAIService
from app.services.rag_service import RAGService
from app.services.blob_sync_service import BlobSyncService
from fastapi import Depends


@lru_cache(maxsize=None)
def get_document_service() -> DocumentProcessingService:
    """Provides a singleton instance of DocumentProcessingService."""
    return DocumentProcessingService()


@lru_cache(maxsize=None)
def get_personas_service() -> PersonasService:
    """Provides a singleton instance of PersonasService."""
    return PersonasService()


@lru_cache(maxsize=None)
def get_openai_service() -> OpenAIService:
    """Provides a singleton instance of OpenAIService."""
    return OpenAIService()


def get_rag_service(
        doc_service: DocumentProcessingService = Depends(get_document_service)
) -> RAGService:
    """Provides an instance of RAGService, injecting its dependencies."""
    return RAGService(document_service=doc_service)


def get_blob_sync_service(
        doc_service: DocumentProcessingService = Depends(get_document_service)
) -> BlobSyncService:
    """Provides an instance of BlobSyncService, injecting its dependencies."""
    return BlobSyncService(document_service=doc_service)
