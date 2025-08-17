"""
Document Processing Services - SOLID Architecture

This module contains all document processing services following SOLID principles:
- Single Responsibility: Each service has one clear purpose
- Open/Closed: Extensible via dependency injection
- Liskov Substitution: All implementations are interchangeable via interfaces
- Interface Segregation: Specific interfaces for each concern
- Dependency Inversion: Depend on abstractions, not concretions
"""

from .docling_document_processor import DoclingDocumentProcessor
from .azure_embedding_service import AzureOpenAIEmbeddingService
from .azure_blob_storage_service import AzureBlobStorageService
from .vector_document_search_service import VectorDocumentSearchService
from .postgres_vector_store_adapter import PostgresVectorStoreAdapter
from .document_management_service import DocumentManagementService

__all__ = [
    "DoclingDocumentProcessor",
    "AzureOpenAIEmbeddingService", 
    "AzureBlobStorageService",
    "VectorDocumentSearchService",
    "PostgresVectorStoreAdapter",
    "DocumentManagementService"
]
