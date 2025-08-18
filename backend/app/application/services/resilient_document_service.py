"""
Resilient Document Processing Service with Cache, Queue, and Recovery mechanisms.
Handles failures gracefully and ensures no work is lost during processing.

Refactored to use SOLID architecture with dependency injection.
"""

import logging
import os
from typing import Dict, List, Any, Optional
from pathlib import Path

from app.application.services.document_processing_service import DocumentProcessingService
from app.core.config import settings

# Import SOLID components
from app.application.services.job_processing.job_processing_factory import JobProcessingFactory
from app.application.interfaces.job_processing_interfaces import IResilientDocumentProcessor
from app.application.interfaces.document_processing import IDocumentManagementService

logger = logging.getLogger(__name__)




class ResilientDocumentService:
    """
    Document processing service with resilience features using SOLID architecture:
    - Persistent cache for processed chunks
    - Queue system for retry mechanism
    - Dead letter queue for failed jobs
    - Recovery from partial failures
    
    This class is a facade over the SOLID architecture components for
    backward compatibility with existing code while migrating to SOLID.
    """

    def __init__(self, base_service: DocumentProcessingService = None, cache_dir: str = None, factory: JobProcessingFactory = None):
        """
        Initialize the resilient service with SOLID architecture.
        
        Args:
            base_service: Base document processing service
            cache_dir: Directory for job processing cache and queues (for backward compatibility)
            factory: Singleton JobProcessingFactory instance (injected from dependencies)
        """
        # Base service for actual processing
        self.base_service = base_service or DocumentProcessingService()
        
        # Configure cache_dir (for backward compatibility)
        if cache_dir:
            self.cache_dir = Path(cache_dir)
        else:
            # Use /tmp/ to avoid repo bloat
            import tempfile
            self.cache_dir = Path(tempfile.gettempdir()) / "narada_jobs"
        
        # Use injected factory or create one (for backward compatibility)
        if factory:
            self.factory = factory
            logger.info("✅ Using injected singleton JobProcessingFactory")
        else:
            # Fallback to creating factory (for backward compatibility)
            self._create_solid_processor(str(self.cache_dir))
            logger.info(f"✅ Created fallback JobProcessingFactory: {self.cache_dir}")
            return
        
        # Create processor from singleton factory
        self._create_processor_from_factory()
        
        logger.info(f"✅ ResilientDocumentService initialized with SOLID singleton architecture: {self.cache_dir}")
    
    def _create_solid_processor(self, cache_dir: str) -> None:
        """Create SOLID processor with dependency injection (fallback for backward compatibility)"""
        try:
            # Configure factory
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
                    'data_dir': cache_dir,
                }
            }
            
            # Create factory (fallback - not recommended for production)
            self.factory = JobProcessingFactory(config)
            logger.warning("⚠️ Creating non-singleton JobProcessingFactory - consider using dependency injection")
            
            # Create processor
            self._create_processor_from_factory()
            
        except Exception as e:
            logger.error(f"❌ Failed to create SOLID processor: {e}")
            raise
    
    def _create_processor_from_factory(self) -> None:
        """Create processor from factory (common logic)"""
        try:
            # Adapt base_service to IDocumentManagementService (adapter pattern)
            document_service_adapter = self._create_document_service_adapter()
            
            # Create resilient processor with all dependencies
            self.processor = self.factory.create_resilient_processor(document_service_adapter)
            
            logger.info("✅ SOLID resilient document processor created successfully from factory")
            
        except Exception as e:
            logger.error(f"❌ Failed to create processor from factory: {e}")
            raise
    
    def _create_document_service_adapter(self) -> IDocumentManagementService:
        """
        Adapter for DocumentProcessingService to IDocumentManagementService.
        
        This adapts the legacy DocumentProcessingService to the new SOLID interface.
        """
        # Create adapter class dynamically
        class DocumentServiceAdapter(IDocumentManagementService):
            def __init__(self, service):
                self.service = service
                self.vector_store = service.vector_store
            
            def process_and_store_document(self, file_path: str) -> Dict[str, Any]:
                """Process document and return processing statistics"""
                try:
                    # Process document chunks
                    chunks = self.service.process_document(file_path)
                    
                    # Generate embeddings
                    texts = [chunk['page_content'] for chunk in chunks]
                    embeddings = self.service._embeddings.embed_documents(texts)
                    
                    # Store in vector store
                    self.vector_store.add_documents(chunks, embeddings)
                    
                    # Generate statistics
                    file_name = Path(file_path).name
                    
                    stats = {
                        "file_name": file_name,
                        "chunks_created": len(chunks),
                        "average_chunk_length": round(sum(len(c["page_content"]) for c in chunks) / max(1, len(chunks))),
                        "content_types": list(set(c["metadata"]["content_type"] for c in chunks if "content_type" in c["metadata"])),
                        "total_pages": len(set(page for c in chunks for page in c["metadata"].get("pages", []))),
                        "has_tables": any(c["metadata"].get("has_tables", False) for c in chunks),
                        "has_formulas": any(c["metadata"].get("has_formulas", False) for c in chunks),
                    }
                    
                    return stats
                    
                except Exception as e:
                    logger.error(f"❌ Document processing failed: {e}")
                    raise
            
            def delete_document(self, source_name: str) -> int:
                """Delete a document and return number of chunks deleted"""
                try:
                    # Delegate to base service
                    return self.service.delete_document(source_name)
                except Exception as e:
                    logger.error(f"❌ Document deletion failed: {e}")
                    raise
            
            def process_blob_document(self, blob_name: str) -> Dict[str, Any]:
                """Process document from blob storage"""
                try:
                    # Download blob to temp file first
                    temp_file_path = self.service.download_blob_to_temp(blob_name)
                    
                    # Process the temp file
                    return self.process_and_store_document(temp_file_path)
                    
                except Exception as e:
                    logger.error(f"❌ Blob document processing failed: {e}")
                    raise
        
        # Return instance of adapter
        return DocumentServiceAdapter(self.base_service)


    def process_document_resilient(self, file_path: str) -> Dict[str, Any]:
        """
        Process document with full resilience features using SOLID architecture.
        
        Args:
            file_path: Path to the document file
            
        Returns:
            Processing statistics
        """
        try:
            # Delegate to SOLID processor
            return self.processor.process_document_resilient(file_path)
            
        except Exception as e:
            logger.error(f"❌ Resilient processing failed: {e}")
            raise


    def process_retry_queue(self) -> Dict[str, Any]:
        """Process jobs from the retry queue using SOLID architecture"""
        try:
            # Delegate to SOLID processor
            return self.processor.retry_failed_jobs()
            
        except Exception as e:
            logger.error(f"❌ Failed to process retry queue: {e}")
            return {"error": str(e), "processed": 0, "failed": 1, "queued": 0}

    def get_processing_stats(self) -> Dict[str, Any]:
        """Get comprehensive processing statistics using SOLID architecture"""
        try:
            # Delegate to SOLID processor
            stats = self.processor.get_processing_statistics()
            
            # Map to legacy format
            return {
                "cache_type": "redis",
                "cache_connected": stats.get("service_health", {}).get("cache_available", False),
                "cache_keys": stats.get("cache_management", {}).get("total_keys", 0),
                "memory_usage": stats.get("cache_management", {}).get("memory_usage", "N/A"),
                "queued_jobs": stats.get("queue_management", {}).get("queue_length", 0),
                "dlq_jobs": stats.get("queue_management", {}).get("dlq_length", 0),
                "job_tracking_dir": str(self.cache_dir),
                "solid_architecture": True
            }
            
        except Exception as e:
            logger.error(f"❌ Failed to get stats: {e}")
            return {"error": str(e)}

    def cleanup_old_cache(self, days: int = 7):
        """Clean up old cached data"""
        try:
            # This is now managed by the individual components
            # But we'll trigger cache cleanup on each component
            
            # Clean processing cache (handles TTL extension/purging)
            self.factory.create_processing_cache().cleanup_expired_data()
            
            # Clean queue (removes old entries)
            self.factory.create_processing_queue().cleanup(days)
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to clean cache: {e}")
            return False

    # Delegate other methods to base service
    def search_documents(self, *args, **kwargs):
        """Delegate search to base service"""
        return self.base_service.search_documents(*args, **kwargs)
    
    def list_documents(self, *args, **kwargs):
        """Delegate list to base service"""
        return self.base_service.list_documents(*args, **kwargs)
    
    def delete_document(self, *args, **kwargs):
        """Delegate delete to base service"""
        return self.base_service.delete_document(*args, **kwargs)
    
    def get_supported_formats(self, *args, **kwargs):
        """Delegate get_supported_formats to base service"""
        return self.base_service.get_supported_formats(*args, **kwargs)
    
    def get_statistics(self, *args, **kwargs):
        """Delegate get_statistics to base service"""
        return self.base_service.get_statistics(*args, **kwargs)
    
    def upload_blob(self, *args, **kwargs):
        """Delegate upload_blob to base service"""
        return self.base_service.upload_blob(*args, **kwargs)
    
    def download_blob_to_temp(self, *args, **kwargs):
        """Delegate download_blob_to_temp to base service"""
        return self.base_service.download_blob_to_temp(*args, **kwargs)


# Factory function
def create_resilient_document_service(cache_dir: str = None) -> ResilientDocumentService:
    """Create and return a new ResilientDocumentService instance"""
    return ResilientDocumentService(cache_dir=cache_dir)
