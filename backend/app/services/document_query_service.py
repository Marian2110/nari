"""
Lightweight Document Query Service for read/management operations.

This service handles all non-processing operations like search, list, delete, statistics
without the overhead of the resilient processing infrastructure.
"""

import logging
from typing import List, Dict, Any, Optional

from app.services.postgres_vector_service import PostgresVectorStore
from app.services.document_processing_service import DocumentProcessingService

logger = logging.getLogger(__name__)


class DocumentQueryService:
    """
    Lightweight service for document query and management operations.
    
    Handles:
    - Document search and retrieval
    - Document listing and statistics
    - Document deletion
    - Blob storage operations
    
    Does NOT handle:
    - Document processing/upload (use ResilientDocumentService)
    - Cache management (use ResilientDocumentService) 
    - Retry/queue mechanisms (use ResilientDocumentService)
    """

    def __init__(self, 
                 vector_store: PostgresVectorStore = None,
                 base_service: DocumentProcessingService = None):
        """Initialize the lightweight query service"""
        
        self.vector_store = vector_store or PostgresVectorStore()
        self.base_service = base_service or DocumentProcessingService()
        
        # Inject vector store into base service if needed
        if hasattr(self.base_service, 'set_vector_store'):
            self.base_service.set_vector_store(self.vector_store)
        
        logger.info("✅ DocumentQueryService initialized for read operations")

    def search_documents(self, 
                        query: str, 
                        k: int = 5, 
                        filter_content_type: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Search documents using semantic similarity.
        
        Args:
            query: Search query text
            k: Maximum number of results to return
            filter_content_type: Optional content type filter
            
        Returns:
            List of search results with metadata
        """
        logger.debug(f"🔍 Searching documents: '{query}' (limit: {k}, filter: {filter_content_type})")
        
        try:
            # Delegate to base service which handles vector operations
            results = self.base_service.search_documents(query, k=k, filter_content_type=filter_content_type)
            
            logger.debug(f"🔍 Found {len(results)} search results")
            return results
            
        except Exception as e:
            logger.error(f"❌ Error in document search: {str(e)}")
            raise

    def list_documents(self) -> List[Dict[str, Any]]:
        """
        List all documents in the vector store.
        
        Returns:
            List of documents with metadata
        """
        logger.debug("📁 Listing all documents")
        
        try:
            # Delegate to base service
            documents = self.base_service.list_documents()
            
            logger.debug(f"📁 Found {len(documents)} documents")
            return documents
            
        except Exception as e:
            logger.error(f"❌ Error listing documents: {str(e)}")
            raise

    def get_statistics(self) -> Dict[str, Any]:
        """
        Get comprehensive document statistics.
        
        Returns:
            Dictionary with statistics about the document collection
        """
        logger.debug("📊 Generating document statistics")
        
        try:
            # Delegate to base service
            stats = self.base_service.get_statistics()
            
            logger.debug(f"📊 Generated stats for {stats.get('total_documents', 0)} documents")
            return stats
            
        except Exception as e:
            logger.error(f"❌ Error generating statistics: {str(e)}")
            raise

    def delete_document(self, document_name: str) -> int:
        """
        Delete a document and all its chunks.
        
        Args:
            document_name: Name of the document to delete
            
        Returns:
            Number of chunks deleted
        """
        logger.info(f"🗑️ Deleting document: '{document_name}'")
        
        try:
            # Delegate to base service
            deleted_count = self.base_service.delete_document(document_name)
            
            if deleted_count > 0:
                logger.info(f"✅ Deleted '{document_name}': {deleted_count} chunks removed")
            else:
                logger.warning(f"⚠️ Document '{document_name}' not found")
                
            return deleted_count
            
        except Exception as e:
            logger.error(f"❌ Error deleting document '{document_name}': {str(e)}")
            raise

    def download_blob_to_temp(self, blob_name: str) -> str:
        """
        Download a blob from Azure Storage to temporary file.
        
        Args:
            blob_name: Name of the blob to download
            
        Returns:
            Path to the temporary file
        """
        logger.debug(f"⬇️ Downloading blob: '{blob_name}'")
        
        try:
            # Delegate to base service
            temp_path = self.base_service.download_blob_to_temp(blob_name)
            
            logger.debug(f"✅ Downloaded blob to: {temp_path}")
            return temp_path
            
        except Exception as e:
            logger.error(f"❌ Error downloading blob '{blob_name}': {str(e)}")
            raise

    def get_supported_formats(self) -> List[str]:
        """
        Get list of supported document formats.
        
        Returns:
            List of supported file extensions
        """
        # Delegate to base service
        return self.base_service.get_supported_formats()
