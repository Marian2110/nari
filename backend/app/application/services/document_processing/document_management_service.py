"""
Document Management Service - Orchestrates document processing components
"""

import logging
import os
import time
from pathlib import Path
from typing import List, Dict, Any

from app.application.interfaces.document_processing import (
    IDocumentProcessor, IEmbeddingService, IBlobStorageService, 
    IDocumentSearchService, IVectorStoreService, IDocumentManagementService,
    IDocumentStatisticsService
)

logger = logging.getLogger(__name__)


class DocumentManagementService(IDocumentManagementService, IDocumentStatisticsService):
    """
    Orchestrates document processing
    """
    
    def __init__(self,
                 document_processor: IDocumentProcessor,
                 embedding_service: IEmbeddingService,
                 vector_store: IVectorStoreService,
                 search_service: IDocumentSearchService = None,
                 blob_storage: IBlobStorageService = None):
        """
        Initialize with injected dependencies.
        
        Args:
            document_processor: Service for processing documents
            embedding_service: Service for generating embeddings
            vector_store: Service for vector storage operations
            search_service: Optional search service (will use basic search if not provided)
            blob_storage: Optional blob storage service
        """
        self.document_processor = document_processor
        self.embedding_service = embedding_service
        self.vector_store = vector_store
        self.search_service = search_service
        self.blob_storage = blob_storage
        
        logger.info("✅ DocumentManagementService initialized with dependency injection")
    
    def process_and_store_document(self, file_path: str) -> Dict[str, Any]:
        """
        Process document and store in vector store.
        
        Args:
            file_path: Path to the document file
            
        Returns:
            Processing statistics
        """
        start_time = time.time()
        file_name = Path(file_path).name
        
        logger.info(f"📄 Processing and storing document: {file_name}")
        
        try:
            # Check if document already exists in vector store
            existing_docs = self.vector_store.get_all_documents()
            existing_sources = {doc.get('source', 'unknown') for doc in existing_docs}
            
            if file_name in existing_sources:
                # Document already exists, raise exception to prevent duplicate
                logger.warning(f"⚠️ Document '{file_name}' already exists in the system")
                raise ValueError(f"Document '{file_name}' already exists in the system. Please use a different filename or delete the existing document first.")
            
            # Step 1: Process document into chunks
            chunks = self.document_processor.process_document(file_path)
            
            if not chunks:
                raise ValueError("No chunks generated from document")
            
            # Step 2: Generate embeddings
            texts = [chunk['page_content'] for chunk in chunks]
            logger.info(f"🔄 Generating embeddings for {len(texts)} chunks")
            embeddings = self.embedding_service.embed_documents(texts)
            
            # Step 3: Add to vector store
            self.vector_store.add_documents(chunks, embeddings)
            
            # Calculate statistics
            processing_time = time.time() - start_time
            
            stats = {
                "file_name": file_name,
                "chunks_created": len(chunks),
                "processing_time_seconds": round(processing_time, 2),
                "average_chunk_length": round(sum(len(c["page_content"]) for c in chunks) / len(chunks)),
                "content_types": list(set(c["metadata"]["content_type"] for c in chunks)),
                "total_pages": len(set(page for c in chunks for page in c["metadata"].get("pages", []))),
                "has_tables": any(c["metadata"].get("has_tables", False) for c in chunks),
                "has_formulas": any(c["metadata"].get("has_formulas", False) for c in chunks)
            }
            
            logger.info(f"✅ Successfully processed {file_name}: {stats['chunks_created']} chunks in {stats['processing_time_seconds']}s")
            return stats
            
        except Exception as e:
            logger.error(f"❌ Failed to process document {file_name}: {e}")
            raise
    
    def process_blob_document(self, blob_name: str) -> Dict[str, Any]:
        """
        Process document from blob storage.
        
        Args:
            blob_name: Name of the blob to process
            
        Returns:
            Processing statistics
        """
        if not self.blob_storage:
            raise ValueError("Blob storage service not configured")
        
        logger.info(f"📥 Processing blob document: {blob_name}")
        
        try:
            # Download blob to temporary file
            temp_path = self.blob_storage.download_to_temp(blob_name)
            
            try:
                # Process with standard document processing
                stats = self.process_and_store_document(temp_path)
                stats['blob_name'] = blob_name
                stats['source_type'] = 'blob_storage'
                return stats
                
            finally:
                # Cleanup temporary file
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
                    logger.debug(f"🧹 Cleaned up temporary file: {temp_path}")
                    
        except Exception as e:
            logger.error(f"❌ Failed to process blob {blob_name}: {e}")
            raise
    
    def delete_document(self, source_name: str) -> int:
        """
        Delete a document and return number of chunks deleted.
        
        Args:
            source_name: Name of the document source to delete
            
        Returns:
            Number of chunks deleted
        """
        try:
            deleted_count = self.vector_store.delete_documents_by_source([source_name])
            logger.info(f"🗑️ Deleted {deleted_count} chunks from {source_name}")
            return deleted_count
            
        except Exception as e:
            logger.error(f"❌ Failed to delete document {source_name}: {e}")
            raise
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get comprehensive document processing statistics.
        
        Returns:
            Dictionary with statistics
        """
        try:
            all_docs = self.vector_store.get_all_documents()
            
            stats = {
                "total_documents": len(set(d.get('source', 'unknown') for d in all_docs)),
                "total_chunks": len(all_docs),
                "content_type_distribution": {},
                "file_type_distribution": {},
                "documents_with_tables": 0,
                "documents_with_formulas": 0,
                "average_chunks_per_document": 0,
                "processor_info": {
                    "document_processor": self.document_processor.__class__.__name__,
                    "embedding_service": self.embedding_service.__class__.__name__,
                    "vector_store": self.vector_store.__class__.__name__,
                    "search_service": self.search_service.__class__.__name__ if self.search_service else None,
                    "blob_storage": self.blob_storage.__class__.__name__ if self.blob_storage else None
                }
            }
            
            # Analyze content and file types
            sources_with_tables = set()
            sources_with_formulas = set()
            
            for doc in all_docs:
                # Content types
                content_type = doc.get('content_type', 'unknown')
                stats['content_type_distribution'][content_type] = \
                    stats['content_type_distribution'].get(content_type, 0) + 1
                
                # File types
                file_type = doc.get('file_type', 'unknown')
                stats['file_type_distribution'][file_type] = \
                    stats['file_type_distribution'].get(file_type, 0) + 1
                
                # Special content tracking
                source = doc.get('source', 'unknown')
                if doc.get('has_tables'):
                    sources_with_tables.add(source)
                if doc.get('has_formulas'):
                    sources_with_formulas.add(source)
            
            stats['documents_with_tables'] = len(sources_with_tables)
            stats['documents_with_formulas'] = len(sources_with_formulas)
            
            if stats['total_documents'] > 0:
                stats['average_chunks_per_document'] = round(
                    stats['total_chunks'] / stats['total_documents'], 1
                )
            
            logger.info(f"📊 Generated statistics for {stats['total_documents']} documents")
            return stats
            
        except Exception as e:
            logger.error(f"❌ Failed to generate statistics: {e}")
            raise
    
    def list_documents(self) -> List[Dict[str, Any]]:
        """
        List all processed documents with metadata.
        
        Returns:
            List of document summaries
        """
        try:
            all_docs = self.vector_store.get_all_documents()
            
            # Group by source file
            doc_stats = {}
            for doc in all_docs:
                source = doc.get('source', 'unknown')
                if source not in doc_stats:
                    doc_stats[source] = {
                        'source': source,
                        'file_type': doc.get('file_type', 'unknown'),
                        'chunk_count': 0,
                        'content_types': set(),
                        'pages': set(),
                        'has_tables': False,
                        'has_formulas': False
                    }
                
                stats = doc_stats[source]
                stats['chunk_count'] += 1
                stats['content_types'].add(doc.get('content_type', 'text'))
                
                # Handle pages safely
                pages = doc.get('pages', [])
                if isinstance(pages, list):
                    stats['pages'].update(pages)
                
                stats['has_tables'] = stats['has_tables'] or doc.get('has_tables', False)
                stats['has_formulas'] = stats['has_formulas'] or doc.get('has_formulas', False)
            
            # Convert sets to lists and add summary stats
            result = []
            for stats in doc_stats.values():
                stats['content_types'] = list(stats['content_types'])
                stats['pages'] = sorted(list(stats['pages']))
                stats['total_pages'] = len(stats['pages'])
                result.append(stats)
            
            logger.info(f"📁 Listed {len(result)} processed documents")
            return result
            
        except Exception as e:
            logger.error(f"❌ Failed to list documents: {e}")
            raise
    
    def search_documents(self, 
                        query: str, 
                        k: int = 5, 
                        filter_content_type: str = None) -> List[Dict[str, Any]]:
        """
        Search documents if search service is available.
        
        Args:
            query: Search query
            k: Number of results
            filter_content_type: Optional content type filter
            
        Returns:
            List of search results
        """
        if not self.search_service:
            raise ValueError("Search service not configured")
        
        return self.search_service.search_documents(query, k, filter_content_type)
    
    def get_supported_formats(self) -> List[str]:
        """Get supported document formats from the document processor"""
        return self.document_processor.get_supported_formats()
    
    def get_service_info(self) -> Dict[str, Any]:
        """
        Get information about configured services.
        
        Returns:
            Dictionary with service information
        """
        return {
            "document_processor": {
                "class": self.document_processor.__class__.__name__,
                "supported_formats": self.get_supported_formats()
            },
            "embedding_service": {
                "class": self.embedding_service.__class__.__name__
            },
            "vector_store": {
                "class": self.vector_store.__class__.__name__
            },
            "search_service": {
                "class": self.search_service.__class__.__name__ if self.search_service else None,
                "available": self.search_service is not None
            },
            "blob_storage": {
                "class": self.blob_storage.__class__.__name__ if self.blob_storage else None,
                "available": self.blob_storage is not None
            }
        }
