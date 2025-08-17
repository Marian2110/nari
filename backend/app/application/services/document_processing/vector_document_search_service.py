"""
Vector Document Search Service - Single responsibility for document search operations
"""

import logging
from typing import List, Dict, Any, Optional

from app.application.interfaces.document_processing import IDocumentSearchService, IEmbeddingService, IVectorStoreService
from app.infrastructure.database.postgres_vector_service import PostgresVectorStore

logger = logging.getLogger(__name__)


class VectorDocumentSearchService(IDocumentSearchService):
    """
    Vector-based document search service.
    
    Single Responsibility: Handle document search using vector similarity only.
    Depends on embedding service and vector store via dependency injection.
    """
    
    def __init__(self, 
                 embedding_service: IEmbeddingService,
                 vector_store: IVectorStoreService = None):
        """
        Initialize vector document search service.
        
        Args:
            embedding_service: Service for generating embeddings
            vector_store: Vector store service for similarity search
        """
        self.embedding_service = embedding_service
        self.vector_store = vector_store or PostgresVectorStore()
        
        logger.info("✅ VectorDocumentSearchService initialized with dependency injection")
    
    def search_documents(self, 
                        query: str, 
                        k: int = 5, 
                        filter_content_type: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Search documents using semantic similarity.
        
        Args:
            query: Search query text
            k: Number of results to return
            filter_content_type: Optional content type filter
            
        Returns:
            List of search results with metadata and scores
        """
        logger.info(f"🔍 Searching documents: '{query[:50]}...' (k={k}, filter={filter_content_type})")
        
        try:
            # Generate query embedding
            query_embedding = self.embedding_service.embed_query(query)
            
            # Perform similarity search
            return self.search_by_embedding(query_embedding, k, filter_content_type)
            
        except Exception as e:
            logger.error(f"❌ Document search failed: {e}")
            raise
    
    def search_by_embedding(self, 
                           query_embedding: List[float], 
                           k: int = 5,
                           filter_content_type: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Search documents using pre-computed embedding.
        
        Args:
            query_embedding: Pre-computed query embedding
            k: Number of results to return
            filter_content_type: Optional content type filter
            
        Returns:
            List of search results with metadata and scores
        """
        logger.debug(f"🔍 Searching by embedding (k={k}, filter={filter_content_type})")
        
        try:
            # Get extra results for filtering if needed
            search_k = k * 2 if filter_content_type else k
            
            # Search vector store
            results = self.vector_store.similarity_search_with_relevance_scores(
                query_embedding, k=search_k
            )
            
            # Filter and format results
            filtered_results = []
            for doc_dict, score in results:
                metadata = doc_dict.get('metadata', {})
                
                # Apply content type filter
                if filter_content_type and metadata.get('content_type') != filter_content_type:
                    continue
                
                # Build enhanced result
                result = {
                    "content": doc_dict['page_content'],
                    "score": score,
                    "source": metadata.get('source', 'unknown'),
                    "content_type": metadata.get('content_type', 'text'),
                    "pages": metadata.get('pages', []),
                    "headings": metadata.get('headings', []),
                    "has_tables": metadata.get('has_tables', False),
                    "has_formulas": metadata.get('has_formulas', False),
                    "context": self._build_context_string(metadata)
                }
                
                filtered_results.append(result)
                
                if len(filtered_results) >= k:
                    break
            
            logger.info(f"🔍 Returning {len(filtered_results)} search results")
            return filtered_results
            
        except Exception as e:
            logger.error(f"❌ Search by embedding failed: {e}")
            raise
    
    def _build_context_string(self, metadata: Dict[str, Any]) -> str:
        """
        Build a human-readable context string from metadata.
        
        Args:
            metadata: Document metadata
            
        Returns:
            Human-readable context string
        """
        parts = []
        
        # Handle pages information
        pages = metadata.get('pages')
        if pages:
            try:
                # Ensure pages is a list before processing
                if isinstance(pages, list) and pages:
                    if len(pages) == 1:
                        parts.append(f"Page {pages[0]}")
                    else:
                        parts.append(f"Pages {min(pages)}-{max(pages)}")
                elif isinstance(pages, str) and pages:
                    # Try to parse string representation
                    import ast
                    try:
                        parsed_pages = ast.literal_eval(pages)
                        if isinstance(parsed_pages, list) and parsed_pages:
                            if len(parsed_pages) == 1:
                                parts.append(f"Page {parsed_pages[0]}")
                            else:
                                parts.append(f"Pages {min(parsed_pages)}-{max(parsed_pages)}")
                    except (ValueError, SyntaxError):
                        # If parsing fails, skip pages info
                        pass
            except Exception:
                # If any error occurs, skip pages info
                pass
        
        # Handle headings
        headings = metadata.get('headings')
        if headings and isinstance(headings, list) and headings:
            # Show last 2 heading levels
            last_headings = headings[-2:]
            parts.append(" > ".join(last_headings))
        
        # Handle content type
        content_type = metadata.get('content_type')
        if content_type and content_type != 'text':
            parts.append(f"[{content_type.title()}]")
        
        return " | ".join(parts) if parts else ""
    
    def search_with_threshold(self, 
                             query: str, 
                             similarity_threshold: float = 0.7,
                             k: int = 10) -> List[Dict[str, Any]]:
        """
        Search documents with a minimum similarity threshold.
        
        Args:
            query: Search query text
            similarity_threshold: Minimum similarity score
            k: Maximum number of results to consider
            
        Returns:
            List of search results above the threshold
        """
        logger.info(f"🔍 Searching with threshold {similarity_threshold}: '{query[:50]}...'")
        
        try:
            # Get more results to filter by threshold
            results = self.search_documents(query, k=k)
            
            # Filter by threshold
            filtered_results = [
                result for result in results 
                if result['score'] >= similarity_threshold
            ]
            
            logger.info(f"🔍 Found {len(filtered_results)} results above threshold {similarity_threshold}")
            return filtered_results
            
        except Exception as e:
            logger.error(f"❌ Threshold search failed: {e}")
            raise
    
    def get_search_statistics(self) -> Dict[str, Any]:
        """
        Get statistics about the search capabilities.
        
        Returns:
            Dictionary with search statistics
        """
        try:
            all_docs = self.vector_store.get_all_documents()
            
            stats = {
                "total_documents": len(set(d.get('source', 'unknown') for d in all_docs)),
                "total_chunks": len(all_docs),
                "embedding_service": self.embedding_service.__class__.__name__,
                "vector_store": self.vector_store.__class__.__name__,
                "searchable_content_types": list(set(
                    d.get('content_type', 'text') for d in all_docs
                ))
            }
            
            logger.debug(f"📊 Generated search statistics: {stats['total_documents']} docs, {stats['total_chunks']} chunks")
            return stats
            
        except Exception as e:
            logger.error(f"❌ Failed to generate search statistics: {e}")
            return {
                "total_documents": 0,
                "total_chunks": 0,
                "embedding_service": self.embedding_service.__class__.__name__,
                "vector_store": self.vector_store.__class__.__name__,
                "error": str(e)
            }
