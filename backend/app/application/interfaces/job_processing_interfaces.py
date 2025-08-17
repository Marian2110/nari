"""
Job Processing Interfaces - Following SOLID principles and Clean Architecture
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class ProcessingStatus(Enum):
    """Document processing status"""
    PENDING = "pending"
    PROCESSING = "processing"  
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"


@dataclass
class ProcessingJob:
    """Job data structure for document processing"""
    job_id: str
    file_path: str
    file_name: str
    file_hash: str
    chunks: List[Dict[str, Any]] = None
    embeddings: List[List[float]] = None
    status: ProcessingStatus = ProcessingStatus.PENDING
    created_at: datetime = None
    updated_at: datetime = None
    retry_count: int = 0
    max_retries: int = 3
    error_message: str = None
    processing_stats: Dict[str, Any] = None

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.utcnow()
        if self.updated_at is None:
            self.updated_at = datetime.utcnow()


class IJobManager(ABC):
    """Interface for managing processing jobs"""
    
    @abstractmethod
    def create_job(self, file_path: str) -> ProcessingJob:
        """
        Create a new processing job.
        
        Args:
            file_path: Path to the document file
            
        Returns:
            Created processing job
        """
        pass
    
    @abstractmethod
    def save_job(self, job: ProcessingJob) -> None:
        """
        Save job state.
        
        Args:
            job: Processing job to save
        """
        pass
    
    @abstractmethod
    def load_job(self, job_id: str) -> Optional[ProcessingJob]:
        """
        Load job by ID.
        
        Args:
            job_id: Job identifier
            
        Returns:
            Processing job or None if not found
        """
        pass
    
    @abstractmethod
    def get_jobs_by_status(self, status: ProcessingStatus) -> List[ProcessingJob]:
        """
        Get all jobs with specific status.
        
        Args:
            status: Job status to filter by
            
        Returns:
            List of jobs with the status
        """
        pass


class IProcessingCache(ABC):
    """Interface for caching processing results"""
    
    @abstractmethod
    def cache_chunks(self, file_hash: str, chunks: List[Dict[str, Any]]) -> None:
        """
        Cache processed chunks.
        
        Args:
            file_hash: File hash as cache key
            chunks: Processed document chunks
        """
        pass
    
    @abstractmethod
    def get_cached_chunks(self, file_hash: str) -> Optional[List[Dict[str, Any]]]:
        """
        Get cached chunks.
        
        Args:
            file_hash: File hash as cache key
            
        Returns:
            Cached chunks or None if not found
        """
        pass
    
    @abstractmethod
    def cache_embeddings(self, file_hash: str, embeddings: List[List[float]]) -> None:
        """
        Cache generated embeddings.
        
        Args:
            file_hash: File hash as cache key
            embeddings: Generated embeddings
        """
        pass
    
    @abstractmethod
    def get_cached_embeddings(self, file_hash: str) -> Optional[List[List[float]]]:
        """
        Get cached embeddings.
        
        Args:
            file_hash: File hash as cache key
            
        Returns:
            Cached embeddings or None if not found
        """
        pass
    
    @abstractmethod
    def clear_cache(self, file_hash: str) -> None:
        """
        Clear cache for specific file.
        
        Args:
            file_hash: File hash to clear
        """
        pass


class IProcessingQueue(ABC):
    """Interface for job queue management"""
    
    @abstractmethod
    def enqueue(self, job: ProcessingJob) -> None:
        """
        Add job to processing queue.
        
        Args:
            job: Job to queue
        """
        pass
    
    @abstractmethod
    def dequeue(self) -> Optional[ProcessingJob]:
        """
        Get next job from queue.
        
        Returns:
            Next job or None if queue is empty
        """
        pass
    
    @abstractmethod
    def add_to_dead_letter_queue(self, job: ProcessingJob, error: str) -> None:
        """
        Add failed job to dead letter queue.
        
        Args:
            job: Failed job
            error: Error description
        """
        pass
    
    @abstractmethod
    def get_queue_size(self) -> int:
        """
        Get current queue size.
        
        Returns:
            Number of jobs in queue
        """
        pass
    
    @abstractmethod
    def get_dead_letter_queue_size(self) -> int:
        """
        Get dead letter queue size.
        
        Returns:
            Number of jobs in dead letter queue
        """
        pass


class IRetryStrategy(ABC):
    """Interface for retry strategies"""
    
    @abstractmethod
    def should_retry(self, job: ProcessingJob, error: Exception) -> bool:
        """
        Determine if job should be retried.
        
        Args:
            job: Failed job
            error: Exception that caused failure
            
        Returns:
            True if job should be retried
        """
        pass
    
    @abstractmethod
    def get_retry_delay(self, job: ProcessingJob) -> float:
        """
        Get delay before retry.
        
        Args:
            job: Job to retry
            
        Returns:
            Delay in seconds
        """
        pass
    
    @abstractmethod
    def increment_retry_count(self, job: ProcessingJob) -> ProcessingJob:
        """
        Increment retry count for job.
        
        Args:
            job: Job to increment retry count
            
        Returns:
            Updated job
        """
        pass


class IResilientDocumentProcessor(ABC):
    """Interface for resilient document processing"""
    
    @abstractmethod
    def process_document_resilient(self, file_path: str) -> Dict[str, Any]:
        """
        Process document with resilience features.
        
        Args:
            file_path: Path to document file
            
        Returns:
            Processing statistics
        """
        pass
    
    @abstractmethod
    def get_processing_status(self, job_id: str) -> Optional[ProcessingStatus]:
        """
        Get processing status for job.
        
        Args:
            job_id: Job identifier
            
        Returns:
            Processing status or None if job not found
        """
        pass
    
    @abstractmethod
    def retry_failed_jobs(self) -> Dict[str, Any]:
        """
        Retry all failed jobs that can be retried.
        
        Returns:
            Retry statistics
        """
        pass
    
    @abstractmethod
    def get_processing_statistics(self) -> Dict[str, Any]:
        """
        Get comprehensive processing statistics.
        
        Returns:
            Processing statistics
        """
        pass
