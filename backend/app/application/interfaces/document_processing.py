"""
Document Processing Interfaces - Following SOLID principles and Clean Architecture
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from pathlib import Path


class IDocumentProcessor(ABC):
    """Interface for document processing operations (conversion + chunking)"""
    
    @abstractmethod
    def process_document(self, file_path: str) -> List[Dict[str, Any]]:
        """
        Process a document into chunks with metadata.
        
        Args:
            file_path: Path to the document file
            
        Returns:
            List of chunks with page_content and metadata
        """
        pass
    
    @abstractmethod
    def get_supported_formats(self) -> List[str]:
        """Get list of supported document formats"""
        pass


class IEmbeddingService(ABC):
    """Interface for embedding generation services"""
    
    @abstractmethod
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple documents.
        
        Args:
            texts: List of text documents
            
        Returns:
            List of embedding vectors
        """
        pass
    
    @abstractmethod
    def embed_query(self, text: str) -> List[float]:
        """
        Generate embedding for a single query.
        
        Args:
            text: Query text
            
        Returns:
            Embedding vector
        """
        pass


class IBlobStorageService(ABC):
    """Interface for blob storage operations"""
    
    @abstractmethod
    def is_available(self) -> bool:
        """Check if blob storage is available"""
        pass
    
    @abstractmethod
    def list_blobs(self, prefix: str = None) -> List[Dict[str, Any]]:
        """List blobs with optional prefix filter"""
        pass
    
    @abstractmethod
    def upload_blob(self, file_path: str, blob_name: str = None) -> bool:
        """Upload file to blob storage"""
        pass
    
    @abstractmethod
    def download_to_temp(self, blob_name: str) -> str:
        """Download blob to temporary file"""
        pass


class IDocumentSearchService(ABC):
    """Interface for document search operations"""
    
    @abstractmethod
    def search_documents(self, 
                        query: str, 
                        k: int = 5, 
                        filter_content_type: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Search documents using semantic similarity.
        
        Args:
            query: Search query
            k: Number of results
            filter_content_type: Optional content type filter
            
        Returns:
            List of search results with metadata and scores
        """
        pass
    
    @abstractmethod
    def search_by_embedding(self, 
                           query_embedding: List[float], 
                           k: int = 5) -> List[Dict[str, Any]]:
        """
        Search documents using pre-computed embedding.
        
        Args:
            query_embedding: Pre-computed query embedding
            k: Number of results
            
        Returns:
            List of search results with metadata and scores
        """
        pass


class IVectorStoreService(ABC):
    """Interface for vector store operations"""
    
    @abstractmethod
    def add_documents(self, documents: List[Dict[str, Any]], embeddings: List[List[float]]) -> None:
        """Add documents with embeddings to vector store"""
        pass
    
    @abstractmethod
    def get_all_documents(self) -> List[Dict[str, Any]]:
        """Get all documents from vector store"""
        pass
    
    @abstractmethod
    def delete_documents_by_source(self, sources: List[str]) -> int:
        """Delete all documents from specified sources"""
        pass
    
    @abstractmethod
    def similarity_search_with_relevance_scores(self, 
                                               query_embedding: List[float], 
                                               k: int = 5) -> List[tuple]:
        """Similarity search with relevance scores"""
        pass


class IDocumentStatisticsService(ABC):
    """Interface for document statistics operations"""
    
    @abstractmethod
    def get_statistics(self) -> Dict[str, Any]:
        """Get comprehensive document processing statistics"""
        pass
    
    @abstractmethod
    def list_documents(self) -> List[Dict[str, Any]]:
        """List all processed documents with metadata"""
        pass


class IDocumentManagementService(ABC):
    """Interface for document management operations"""
    
    @abstractmethod
    def delete_document(self, source_name: str) -> int:
        """Delete a document and return number of chunks deleted"""
        pass
    
    @abstractmethod
    def process_and_store_document(self, file_path: str) -> Dict[str, Any]:
        """Process document and store in vector store"""
        pass
    
    @abstractmethod
    def process_blob_document(self, blob_name: str) -> Dict[str, Any]:
        """Process document from blob storage"""
        pass
