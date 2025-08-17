"""
PostgreSQL Vector Store Adapter - Implements IVectorStoreService interface
"""

import logging
from typing import List, Dict, Any

from app.application.interfaces.document_processing import IVectorStoreService
from app.infrastructure.database.postgres_vector_service import PostgresVectorStore

logger = logging.getLogger(__name__)


class PostgresVectorStoreAdapter(IVectorStoreService):
    """
    Adapter pattern for PostgresVectorStore to implement IVectorStoreService.
    
    This allows the existing PostgresVectorStore to work with the new interface
    without modification, following the Open/Closed Principle.
    """
    
    def __init__(self, postgres_vector_store: PostgresVectorStore = None):
        """
        Initialize the adapter with a PostgresVectorStore instance.
        
        Args:
            postgres_vector_store: The PostgresVectorStore to adapt
        """
        self._vector_store = postgres_vector_store or PostgresVectorStore()
        logger.info("✅ PostgresVectorStoreAdapter initialized")
    
    def add_documents(self, documents: List[Dict[str, Any]], embeddings: List[List[float]]) -> None:
        """
        Add documents with embeddings to vector store.
        
        Args:
            documents: List of documents with page_content and metadata
            embeddings: List of embedding vectors corresponding to documents
        """
        try:
            self._vector_store.add_documents(documents, embeddings)
            logger.debug(f"✅ Added {len(documents)} documents to vector store")
        except Exception as e:
            logger.error(f"❌ Failed to add documents to vector store: {e}")
            raise
    
    def get_all_documents(self) -> List[Dict[str, Any]]:
        """
        Get all documents from vector store.
        
        Returns:
            List of all documents in the vector store
        """
        try:
            return self._vector_store.get_all_documents()
        except Exception as e:
            logger.error(f"❌ Failed to get all documents from vector store: {e}")
            raise
    
    def delete_documents_by_source(self, sources: List[str]) -> int:
        """
        Delete all documents from specified sources.
        
        Args:
            sources: List of source names to delete
            
        Returns:
            Number of documents deleted
        """
        try:
            return self._vector_store.delete_documents_by_source(sources)
        except Exception as e:
            logger.error(f"❌ Failed to delete documents by source: {e}")
            raise
    
    def similarity_search_with_relevance_scores(self, 
                                               query_embedding: List[float], 
                                               k: int = 5) -> List[tuple]:
        """
        Similarity search with relevance scores.
        
        Args:
            query_embedding: Query embedding vector
            k: Number of results to return
            
        Returns:
            List of tuples (document_dict, relevance_score)
        """
        try:
            return self._vector_store.similarity_search_with_relevance_scores(query_embedding, k=k)
        except Exception as e:
            logger.error(f"❌ Failed to perform similarity search: {e}")
            raise
    
    @property
    def wrapped_store(self) -> PostgresVectorStore:
        """
        Get the wrapped PostgresVectorStore instance.
        
        Returns:
            The underlying PostgresVectorStore
        """
        return self._vector_store
