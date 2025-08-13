"""
Enhanced PostgreSQL Vector Service with Transactional Batch Processing
Combines the benefits of caching with transactional guarantees.
"""

import logging
from contextlib import contextmanager
from typing import List, Dict, Any, Optional

from app.services.postgres_vector_service import PostgresVectorStore
from app.services.redis_cache_service import get_redis_cache

logger = logging.getLogger(__name__)


class EnhancedPostgresVectorService(PostgresVectorStore):
    """
    Enhanced PostgreSQL Vector Service with:
    - Transactional batch processing with rollback
    - Smart cache integration  
    - Partial failure recovery
    - Batch size optimization
    """

    def __init__(self):
        super().__init__()
        self.cache = get_redis_cache()

    @contextmanager
    def transactional_session(self):
        """Context manager for transactional database operations"""
        session = self.SessionLocal()
        try:
            yield session
            session.commit()
            logger.info("✅ Transaction committed successfully")
        except Exception as e:
            session.rollback()
            logger.error(f"❌ Transaction rolled back due to error: {e}")
            raise
        finally:
            session.close()

    def add_documents_transactional(self,
                                    documents: List[Dict[str, Any]],
                                    embeddings: List[List[float]],
                                    file_hash: str,
                                    batch_size: int = 100) -> Dict[str, Any]:
        """
        Add documents with full transactional guarantees and smart caching
        
        Args:
            documents: List of document dictionaries
            embeddings: List of embeddings
            file_hash: Unique identifier for caching
            batch_size: Number of documents per database batch
            
        Returns:
            Processing statistics
        """
        if len(documents) != len(embeddings):
            raise ValueError("Number of documents must match number of embeddings")

        total_docs = len(documents)
        logger.info(f"🚀 Starting transactional processing: {total_docs} documents")

        # Phase 1: Check cache for already processed file
        cache_key = f"processed_docs:{file_hash}"
        cached_result = self.cache.get_job_metadata(cache_key)
        if cached_result:
            logger.info(f"📦 File already processed, skipping: {file_hash}")
            return cached_result

        stats = {
            "file_hash": file_hash,
            "total_documents": total_docs,
            "batches_processed": 0,
            "documents_inserted": 0,
            "processing_time_seconds": 0,
            "cache_used": False,
            "rollback_occurred": False
        }

        start_time = __import__('time').time()

        try:
            # Phase 2: Transactional batch processing
            with self.transactional_session() as session:

                # Process in batches for memory efficiency
                total_batches = (total_docs + batch_size - 1) // batch_size

                for batch_num in range(total_batches):
                    batch_start = batch_num * batch_size
                    batch_end = min(batch_start + batch_size, total_docs)

                    batch_docs = documents[batch_start:batch_end]
                    batch_embeddings = embeddings[batch_start:batch_end]

                    logger.info(f"📦 Processing batch {batch_num + 1}/{total_batches} "
                                f"({batch_end - batch_start} documents)")

                    # Create database objects for this batch
                    db_documents = []
                    for doc_data, embedding in zip(batch_docs, batch_embeddings):
                        content = doc_data.get('page_content', '') or doc_data.get('content', '')
                        metadata = doc_data.get('metadata', {})

                        from app.services.postgres_vector_service import Document
                        db_doc = Document(
                            content=content,
                            metadata_source=metadata.get('source', ''),
                            metadata_file_type=metadata.get('file_type', ''),
                            metadata_json=str(metadata) if metadata else '{}',
                            embedding=embedding
                        )
                        db_documents.append(db_doc)

                    # Add batch to session (will be committed at end of transaction)
                    session.add_all(db_documents)

                    # Track progress
                    stats["batches_processed"] += 1
                    stats["documents_inserted"] += len(db_documents)

                    logger.info(f"✅ Batch {batch_num + 1} prepared for transaction")

                # If we reach here, all batches were successful
                # Transaction commits in the context manager

            # Phase 3: Cache success result  
            processing_time = __import__('time').time() - start_time
            stats["processing_time_seconds"] = round(processing_time, 2)
            stats["status"] = "completed"

            # Cache the successful processing result
            self.cache.cache_job_metadata(cache_key, stats, ttl=7 * 24 * 3600)  # 7 days

            logger.info(f"✅ Transactional processing completed: {total_docs} documents "
                        f"in {processing_time:.2f}s")

            return stats

        except Exception as e:
            # Phase 4: Handle failure
            stats["rollback_occurred"] = True
            stats["error_message"] = str(e)
            stats["status"] = "failed"

            processing_time = __import__('time').time() - start_time
            stats["processing_time_seconds"] = round(processing_time, 2)

            logger.error(f"❌ Transactional processing failed after {processing_time:.2f}s: {e}")

            # Don't cache failures - allow retry
            raise

    def add_documents_with_recovery(self,
                                    documents: List[Dict[str, Any]],
                                    embeddings: List[List[float]],
                                    file_hash: str,
                                    max_retries: int = 3) -> Dict[str, Any]:
        """
        Add documents with automatic retry and recovery
        
        Args:
            documents: List of document dictionaries  
            embeddings: List of embeddings
            file_hash: Unique identifier for the file
            max_retries: Maximum number of retry attempts
            
        Returns:
            Processing statistics
        """

        for attempt in range(max_retries + 1):
            try:
                logger.info(f"🔄 Processing attempt {attempt + 1}/{max_retries + 1}")

                result = self.add_documents_transactional(
                    documents, embeddings, file_hash
                )

                return result

            except Exception as e:
                error_msg = str(e)
                logger.error(f"❌ Attempt {attempt + 1} failed: {error_msg}")

                if attempt < max_retries:
                    # Exponential backoff for retries
                    import time
                    delay = 2 ** attempt
                    logger.warning(f"⏳ Waiting {delay}s before retry...")
                    time.sleep(delay)
                else:
                    # Final failure
                    logger.error(f"💀 All {max_retries + 1} attempts failed")
                    raise

    def cleanup_failed_processing(self, file_hash: str):
        """
        Clean up any partial data from failed processing
        
        Args:
            file_hash: File hash to clean up
        """
        try:
            # Clear any cache related to this file
            cache_patterns = [
                f"chunks:{file_hash}",
                f"embeddings:{file_hash}",
                f"processed_docs:{file_hash}"
            ]

            for pattern in cache_patterns:
                try:
                    self.cache.clear_cache(pattern.split(':')[0])
                    logger.info(f"🧹 Cleared cache pattern: {pattern}")
                except Exception as cache_error:
                    logger.warning(f"⚠️ Failed to clear cache {pattern}: {cache_error}")

            logger.info(f"✅ Cleanup completed for {file_hash}")

        except Exception as e:
            logger.error(f"❌ Cleanup failed for {file_hash}: {e}")

    def get_processing_status(self, file_hash: str) -> Optional[Dict[str, Any]]:
        """
        Get processing status for a file
        
        Args:
            file_hash: File hash to check
            
        Returns:
            Processing status or None if not found
        """
        cache_key = f"processed_docs:{file_hash}"
        return self.cache.get_job_metadata(cache_key)
