"""
Resilient Document Processing Service with Cache, Queue, and Recovery mechanisms.
Handles failures gracefully and ensures no work is lost during processing.
"""

import logging
from pathlib import Path
from typing import Dict, Any

from app.application.interfaces.document_processing import IDocumentManagementService
from app.application.services.document_processing_service import DocumentProcessingService
from app.application.services.job_processing.job_processing_factory import JobProcessingFactory

logger = logging.getLogger(__name__)


class ResilientDocumentService:
    """
    Document processing service with resilience features:
    - Persistent cache for processed chunks
    - Queue system for retry mechanism
    - Dead letter queue for failed jobs
    - Recovery from partial failures
    """

    def __init__(self, base_service: DocumentProcessingService = None, factory: JobProcessingFactory = None):
        """
        Initialize the resilient service.

        Args:
            base_service: Base document processing service
            factory: JobProcessingFactory instance
        """
        # Base service for actual processing
        self.base_service = base_service or DocumentProcessingService()

        if not factory:
            raise ValueError("JobProcessingFactory is required - use dependency injection")

        self.factory = factory
        logger.debug("Using injected singleton JobProcessingFactory")

        # Create processor from singleton factory
        self._create_processor_from_factory()

        # Initialize cache directory properties from factory configuration
        self._initialize_cache_properties()

    def _initialize_cache_properties(self) -> None:
        """
        Initialize cache directory properties for admin interface compatibility.
        This provides access to cache directories for monitoring and cleanup.
        """
        try:
            # Get cache directory from factory configuration
            base_cache_dir = Path("./cache")

            # Set up cache directory structure (compatible with admin endpoints)
            self.cache_dir = base_cache_dir
            self.chunks_cache_dir = base_cache_dir / "chunks"
            self.embeddings_cache_dir = base_cache_dir / "embeddings"
            self.jobs_cache_dir = base_cache_dir / "jobs"
            self.queue_dir = base_cache_dir / "queue"
            self.dlq_dir = base_cache_dir / "dlq"

            # Ensure directories exist
            for dir_path in [self.cache_dir, self.chunks_cache_dir, self.embeddings_cache_dir,
                             self.jobs_cache_dir, self.queue_dir, self.dlq_dir]:
                dir_path.mkdir(parents=True, exist_ok=True)

            logger.debug(f"Cache directories initialized: {self.cache_dir}")

        except Exception as e:
            logger.warning(f"Failed to initialize cache properties: {e}")
            # Set fallback values
            self.cache_dir = Path("./cache")
            self.chunks_cache_dir = self.cache_dir / "chunks"
            self.embeddings_cache_dir = self.cache_dir / "embeddings"
            self.jobs_cache_dir = self.cache_dir / "jobs"
            self.queue_dir = self.cache_dir / "queue"
            self.dlq_dir = self.cache_dir / "dlq"

    def _create_processor_from_factory(self) -> None:
        """Create processor from factory (common logic)"""
        try:
            # Adapt base_service to IDocumentManagementService (adapter pattern)
            document_service_adapter = self._create_document_service_adapter()

            # Create resilient processor with all dependencies
            self.processor = self.factory.create_resilient_processor(document_service_adapter)

            logger.debug("Resilient document processor created successfully from factory")

        except Exception as e:
            logger.error(f"Failed to create processor from factory: {e}")
            raise

    def _create_document_service_adapter(self) -> IDocumentManagementService:
        """
        Adapter for DocumentProcessingService to IDocumentManagementService.

        This adapts the legacy DocumentProcessingService to the new SOLID interface.
        """

        # Create adapter class dynamically
        class DocumentServiceAdapter(IDocumentManagementService):
            def __init__(self, service, processing_cache=None):
                super().__init__()
                self.service = service
                self.vector_store = service.vector_store
                self.processing_cache = processing_cache

            def process_and_store_document(self, file_path: str) -> Dict[str, Any]:
                """Process document and return processing statistics"""
                try:
                    file_name = Path(file_path).name

                    # Check if document already exists in vector store
                    existing_docs = self.vector_store.get_all_documents()
                    existing_sources = {doc.get('source', 'unknown') for doc in existing_docs}

                    if file_name in existing_sources:
                        # Document already exists, raise exception to prevent duplicate
                        raise ValueError(
                            f"Document '{file_name}' already exists in the system. Please use a different filename or delete the existing document first.")

                    # Process document chunks
                    chunks = self.service.process_document(file_path)

                    # Generate embeddings
                    texts = [chunk['page_content'] for chunk in chunks]
                    embeddings = self.service._embeddings.embed_documents(texts)

                    # Store in vector store
                    self.vector_store.add_documents(chunks, embeddings)

                    # Cache results for future duplicate uploads (uses same hash logic as JobManager)
                    try:
                        import hashlib
                        sha256 = hashlib.sha256()
                        with open(file_path, 'rb') as _f:
                            for _chunk in iter(lambda: _f.read(8192), b''):
                                sha256.update(_chunk)
                        file_hash = sha256.hexdigest()[:16]
                        if self.processing_cache:
                            self.processing_cache.cache_chunks(file_hash, chunks)
                            self.processing_cache.cache_embeddings(file_hash, embeddings)
                    except Exception as cache_err:
                        logger.debug(f"Skipping caching for {file_name}: {cache_err}")

                    # Generate statistics
                    file_name = Path(file_path).name

                    stats = {
                        "file_name": file_name,
                        "chunks_created": len(chunks),
                        "average_chunk_length": round(
                            sum(len(c["page_content"]) for c in chunks) / max(1, len(chunks))),
                        "content_types": list(
                            set(c["metadata"]["content_type"] for c in chunks if "content_type" in c["metadata"])),
                        "total_pages": len(set(page for c in chunks for page in c["metadata"].get("pages", []))),
                        "has_tables": any(c["metadata"].get("has_tables", False) for c in chunks),
                        "has_formulas": any(c["metadata"].get("has_formulas", False) for c in chunks),
                    }

                    return stats

                except Exception as e:
                    logger.error(f"Document processing failed: {e}")
                    raise

            def delete_document(self, source_name: str) -> int:
                """Delete a document and return number of chunks deleted"""
                try:
                    # Delegate to base service
                    return self.service.delete_document(source_name)
                except Exception as e:
                    logger.error(f"Document deletion failed: {e}")
                    raise

            def process_blob_document(self, blob_name: str) -> Dict[str, Any]:
                """Process document from blob storage"""
                try:
                    # Download blob to temp file first
                    temp_file_path = self.service.download_blob_to_temp(blob_name)

                    # Process the temp file
                    return self.process_and_store_document(temp_file_path)

                except Exception as e:
                    logger.error(f"Blob document processing failed: {e}")
                    raise

        # Return instance of adapter (inject processing cache for write-through caching)
        try:
            processing_cache = self.factory.create_processing_cache()
        except Exception:
            processing_cache = None
        return DocumentServiceAdapter(self.base_service, processing_cache)

    def process_document_resilient(self, file_path: str) -> Dict[str, Any]:
        """
        Process document with full resilience features.

        Args:
            file_path: Path to the document file

        Returns:
            Processing statistics
        """
        try:
            return self.processor.process_document_resilient(file_path)

        except Exception as e:
            logger.error(f"Resilient processing failed: {e}")
            raise

    def process_retry_queue(self) -> Dict[str, Any]:
        """Process jobs from the retry queue"""
        try:
            return self.processor.retry_failed_jobs()

        except Exception as e:
            logger.error(f"Failed to process retry queue: {e}")
            return {"error": str(e), "processed": 0, "failed": 1, "queued": 0}

    def get_processing_stats(self) -> Dict[str, Any]:
        """Get comprehensive processing statistics"""
        try:
            stats = self.processor.get_processing_statistics()

            return {
                "cache_type": "redis",
                "cache_connected": stats.get("service_health", {}).get("cache_available", False),
                "cache_keys": stats.get("cache_management", {}).get("total_keys", 0),
                "memory_usage": stats.get("cache_management", {}).get("memory_usage", "N/A"),
                "queued_jobs": stats.get("queue_management", {}).get("queue_length", 0),
                "dlq_jobs": stats.get("queue_management", {}).get("dlq_length", 0),
            }

        except Exception as e:
            logger.error(f"Failed to get stats: {e}")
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
            logger.error(f"Failed to clean cache: {e}")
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
