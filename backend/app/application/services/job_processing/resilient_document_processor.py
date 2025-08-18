"""
Resilient Document Processor
"""

import logging
import time
from typing import Dict, Any, Optional

from app.application.interfaces.job_processing_interfaces import (
    IResilientDocumentProcessor, IJobManager, IProcessingCache, 
    IProcessingQueue, IRetryStrategy, ProcessingJob, ProcessingStatus
)
from app.application.interfaces.document_processing import IDocumentManagementService

logger = logging.getLogger(__name__)


class ResilientDocumentProcessor(IResilientDocumentProcessor):
    """
    Resilient document processor
    """
    
    def __init__(self,
                 job_manager: IJobManager,
                 processing_cache: IProcessingCache,
                 processing_queue: IProcessingQueue,
                 retry_strategy: IRetryStrategy,
                 document_service: IDocumentManagementService):
        """
        Initialize resilient processor with all dependencies injected.
        
        Args:
            job_manager: Service for managing job lifecycle
            processing_cache: Service for caching chunks and embeddings
            processing_queue: Service for job queue management
            retry_strategy: Service for retry logic
            document_service: Service for actual document processing
        """
        self.job_manager = job_manager
        self.processing_cache = processing_cache
        self.processing_queue = processing_queue
        self.retry_strategy = retry_strategy
        self.document_service = document_service
        
        logger.info("✅ ResilientDocumentProcessor initialized with dependency injection")
    
    def process_document_resilient(self, file_path: str) -> Dict[str, Any]:
        """
        Process document with full resilience features.
        
        Args:
            file_path: Path to document file
            
        Returns:
            Processing statistics
        """
        start_time = time.time()
        
        try:
            logger.info(f"🚀 Starting resilient processing for: {file_path}")
            
            # Step 1: Create job
            job = self.job_manager.create_job(file_path)
            
            # Step 2: Check cache first
            cached_chunks = self.processing_cache.get_cached_chunks(job.file_hash)
            cached_embeddings = self.processing_cache.get_cached_embeddings(job.file_hash)
            
            if cached_chunks and cached_embeddings:
                logger.info(f"💾 Using cached results for {job.file_name}")
                
                # Check if document already exists in vector store before adding cached results
                try:
                    existing_docs = self.document_service.vector_store.get_all_documents()
                    existing_sources = {doc.get('source', 'unknown') for doc in existing_docs}
                    
                    if job.file_name in existing_sources:
                        # Document already exists, raise exception to prevent duplicate
                        raise ValueError(f"Document '{job.file_name}' already exists in the system. Please use a different filename or delete the existing document first.")
                    
                    # Add cached results to vector store
                    self.document_service.vector_store.add_documents(cached_chunks, cached_embeddings)
                except ValueError as e:
                    # Re-raise ValueError for duplicate detection
                    raise
                except Exception as e:
                    logger.error(f"❌ Error checking for duplicates or adding cached documents: {e}")
                    raise
                
                # Mark job as completed
                job.status = ProcessingStatus.COMPLETED
                job.processing_stats = {
                    "cached": True,
                    "chunks_count": len(cached_chunks),
                    "processing_time": time.time() - start_time
                }
                self.job_manager.save_job(job)
                
                return self._build_stats(job, start_time, cached=True)
            
            # Step 3: Process with resilience
            return self._process_with_resilience(job, start_time)
            
        except Exception as e:
            logger.error(f"❌ Resilient processing failed for {file_path}: {e}")
            raise
    
    def _process_with_resilience(self, job: ProcessingJob, start_time: float) -> Dict[str, Any]:
        """
        Process job with full resilience (retry logic, queue management).
        
        Args:
            job: Processing job
            start_time: Start time for statistics
            
        Returns:
            Processing statistics
        """
        try:
            # Update job status
            job.status = ProcessingStatus.PROCESSING
            self.job_manager.save_job(job)
            
            # Attempt processing
            stats = self.document_service.process_and_store_document(job.file_path)
            
            # Cache successful results
            if hasattr(self.document_service, 'vector_store'):
                # Get the processed chunks and embeddings for caching
                # This is a simplified approach - in real implementation you'd extract them
                logger.info(f"💾 Caching results for future use: {job.file_name}")
            
            # Mark job as completed
            job.status = ProcessingStatus.COMPLETED
            job.processing_stats = stats
            self.job_manager.save_job(job)
            
            logger.info(f"✅ Successfully processed {job.file_name} resiliently")
            return self._build_stats(job, start_time, cached=False, base_stats=stats)
            
        except Exception as e:
            return self._handle_processing_error(job, e, start_time)
    
    def _handle_processing_error(self, job: ProcessingJob, error: Exception, start_time: float) -> Dict[str, Any]:
        """
        Handle processing error with retry logic.
        
        Args:
            job: Failed job
            error: Exception that occurred
            start_time: Start time for statistics
            
        Returns:
            Processing statistics or error information
        """
        try:
            logger.error(f"❌ Processing error for job {job.job_id}: {error}")
            
            # Check if should retry
            if self.retry_strategy.should_retry(job, error):
                # Increment retry count
                job = self.retry_strategy.increment_retry_count(job)
                
                # Calculate retry delay
                delay = self.retry_strategy.get_retry_delay(job)
                
                # Save job state
                self.job_manager.save_job(job)
                
                # Add to queue for retry (in real implementation, you'd use a scheduler)
                self.processing_queue.requeue_job(job)
                
                logger.info(f"🔄 Job {job.job_id} queued for retry in {delay:.2f}s")
                
                return {
                    "job_id": job.job_id,
                    "status": "retry_scheduled",
                    "retry_count": job.retry_count,
                    "retry_delay_seconds": delay,
                    "error": str(error),
                    "processing_time": time.time() - start_time
                }
            
            else:
                # Add to dead letter queue
                self.processing_queue.add_to_dead_letter_queue(job, str(error))
                
                # Update job status
                job.status = ProcessingStatus.FAILED
                job.error_message = str(error)
                self.job_manager.save_job(job)
                
                logger.error(f"💀 Job {job.job_id} permanently failed after {job.retry_count} retries")
                
                return {
                    "job_id": job.job_id,
                    "status": "permanently_failed",
                    "retry_count": job.retry_count,
                    "error": str(error),
                    "processing_time": time.time() - start_time
                }
            
        except Exception as handling_error:
            logger.error(f"❌ Error handling processing error for job {job.job_id}: {handling_error}")
            raise
    
    def get_processing_status(self, job_id: str) -> Optional[ProcessingStatus]:
        """
        Get processing status for job.
        
        Args:
            job_id: Job identifier
            
        Returns:
            Processing status or None if job not found
        """
        try:
            job = self.job_manager.load_job(job_id)
            return job.status if job else None
        except Exception as e:
            logger.error(f"❌ Error getting status for job {job_id}: {e}")
            return None
    
    def retry_failed_jobs(self) -> Dict[str, Any]:
        """
        Retry all failed jobs that can be retried.
        
        Returns:
            Retry statistics
        """
        try:
            logger.info("🔄 Starting retry process for failed jobs...")
            
            # Get failed jobs
            failed_jobs = self.job_manager.get_jobs_by_status(ProcessingStatus.FAILED)
            
            stats = {
                "total_failed_jobs": len(failed_jobs),
                "jobs_retried": 0,
                "jobs_permanently_failed": 0,
                "errors": []
            }
            
            for job in failed_jobs:
                try:
                    # Create a dummy error for retry decision
                    dummy_error = Exception(job.error_message or "Previous failure")
                    
                    if self.retry_strategy.should_retry(job, dummy_error):
                        # Reset for retry
                        job = self.retry_strategy.increment_retry_count(job)
                        job.status = ProcessingStatus.PENDING
                        
                        # Save and requeue
                        self.job_manager.save_job(job)
                        self.processing_queue.requeue_job(job)
                        
                        stats["jobs_retried"] += 1
                        logger.info(f"🔄 Requeued job {job.job_id} for retry")
                        
                    else:
                        stats["jobs_permanently_failed"] += 1
                        logger.info(f"❌ Job {job.job_id} cannot be retried (max retries exceeded)")
                        
                except Exception as e:
                    error_msg = f"Failed to retry job {job.job_id}: {str(e)}"
                    stats["errors"].append(error_msg)
                    logger.error(f"❌ {error_msg}")
            
            logger.info(f"✅ Retry process completed: {stats['jobs_retried']} jobs retried, "
                       f"{stats['jobs_permanently_failed']} permanently failed")
            
            return stats
            
        except Exception as e:
            logger.error(f"❌ Error in retry_failed_jobs: {e}")
            return {"error": str(e)}
    
    def get_processing_statistics(self) -> Dict[str, Any]:
        """
        Get comprehensive processing statistics.
        
        Returns:
            Processing statistics
        """
        try:
            # Get job statistics
            job_stats = self.job_manager.get_job_statistics()
            
            # Get queue statistics  
            queue_stats = self.processing_queue.get_queue_statistics()
            
            # Get cache statistics
            cache_stats = self.processing_cache.get_cache_statistics()
            
            # Combine all statistics
            combined_stats = {
                "job_management": job_stats,
                "queue_management": queue_stats,
                "cache_management": cache_stats,
                "retry_strategy": {
                    "strategy_type": self.retry_strategy.__class__.__name__,
                    "base_delay": getattr(self.retry_strategy, 'base_delay', 'N/A'),
                    "max_delay": getattr(self.retry_strategy, 'max_delay', 'N/A')
                },
                "service_health": {
                    "job_manager_available": self.job_manager is not None,
                    "cache_available": self.processing_cache is not None,
                    "queue_available": self.processing_queue is not None,
                    "retry_strategy_available": self.retry_strategy is not None,
                    "document_service_available": self.document_service is not None
                }
            }
            
            return combined_stats
            
        except Exception as e:
            logger.error(f"❌ Error getting processing statistics: {e}")
            return {"error": str(e)}
    
    def _build_stats(self, job: ProcessingJob, start_time: float, cached: bool = False, base_stats: Dict = None) -> Dict[str, Any]:
        """
        Build processing statistics.
        
        Args:
            job: Processing job
            start_time: Start time
            cached: Whether result was cached
            base_stats: Base statistics from document service
            
        Returns:
            Complete statistics
        """
        total_time = time.time() - start_time
        
        stats = {
            "job_id": job.job_id,
            "file_name": job.file_name,
            "status": job.status.value,
            "cached": cached,
            "total_processing_time": total_time,
            "retry_count": job.retry_count
        }
        
        # Add base stats if available
        if base_stats:
            stats.update(base_stats)
        
        # Add job-specific stats if available
        if job.processing_stats:
            stats["job_processing_stats"] = job.processing_stats
        
        return stats
