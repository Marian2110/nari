"""
Exponential Backoff Retry Strategy - Single responsibility for retry logic
"""

import logging
import math
import random
from typing import Dict, Type
from datetime import datetime

from app.application.interfaces.job_processing_interfaces import (
    IRetryStrategy, ProcessingJob, ProcessingStatus
)

logger = logging.getLogger(__name__)


class ExponentialBackoffRetryStrategy(IRetryStrategy):
    """
    Exponential backoff retry strategy implementation.
    
    Single Responsibility: Determine retry logic with exponential backoff.
    No dependencies on job management, queues, or caching.
    """
    
    def __init__(self, 
                 base_delay: float = 1.0,
                 max_delay: float = 300.0,
                 exponential_base: float = 2.0,
                 jitter: bool = True,
                 retryable_exceptions: Dict[Type[Exception], bool] = None):
        """
        Initialize exponential backoff retry strategy.
        
        Args:
            base_delay: Base delay in seconds for first retry
            max_delay: Maximum delay in seconds
            exponential_base: Base for exponential calculation
            jitter: Whether to add random jitter to delay
            retryable_exceptions: Dict mapping exception types to retry decision
        """
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.exponential_base = exponential_base
        self.jitter = jitter
        
        # Default retryable exceptions
        self.retryable_exceptions = retryable_exceptions or {
            # Network/API related errors - retryable
            ConnectionError: True,
            TimeoutError: True,
            # File system errors - retryable  
            FileNotFoundError: False,  # File issues usually not retryable
            PermissionError: False,    # Permission issues need manual intervention
            # Generic errors - retryable with limits
            Exception: True,           # Generic catch-all - retryable
        }
        
        logger.info(f"✅ ExponentialBackoffRetryStrategy initialized "
                   f"(base_delay: {base_delay}s, max_delay: {max_delay}s, exponential_base: {exponential_base})")
    
    def should_retry(self, job: ProcessingJob, error: Exception) -> bool:
        """
        Determine if job should be retried.
        
        Args:
            job: Failed job
            error: Exception that caused failure
            
        Returns:
            True if job should be retried
        """
        try:
            # Check if we've exceeded max retries
            if job.retry_count >= job.max_retries:
                logger.info(f"❌ Job {job.job_id} exceeded max retries ({job.retry_count}/{job.max_retries})")
                return False
            
            # Check if error type is retryable
            error_type = type(error)
            is_retryable = self._is_error_retryable(error_type, error)
            
            if not is_retryable:
                logger.info(f"❌ Job {job.job_id} failed with non-retryable error: {error_type.__name__}")
                return False
            
            # Check for specific error patterns that shouldn't be retried
            error_message = str(error).lower()
            logger.info(f"🔍 Checking error message for non-retryable patterns: '{error_message}'")
            
            non_retryable_patterns = [
                "authentication failed",
                "unauthorized",
                "access denied", 
                "invalid api key",
                "quota exceeded permanently",
                "file format not supported",
                "corrupted file",
                "already exists",  # Duplicate documents should not be retried
                "duplicate document",  # Alternative duplicate error message
            ]
            
            for pattern in non_retryable_patterns:
                if pattern in error_message:
                    logger.info(f"❌ Job {job.job_id} failed with non-retryable error pattern: '{pattern}' found in '{error_message}'")
                    return False
                    
            logger.info(f"✅ No non-retryable patterns found in error message: '{error_message}'")
            
            logger.info(f"✅ Job {job.job_id} is retryable (attempt {job.retry_count + 1}/{job.max_retries})")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error in should_retry for job {job.job_id}: {e}")
            # Err on the side of caution - don't retry if we can't determine
            return False
    
    def get_retry_delay(self, job: ProcessingJob) -> float:
        """
        Get delay before retry using exponential backoff.
        
        Args:
            job: Job to retry
            
        Returns:
            Delay in seconds
        """
        try:
            # Calculate exponential delay: base_delay * (exponential_base ^ retry_count)
            delay = self.base_delay * (self.exponential_base ** job.retry_count)
            
            # Apply maximum delay limit
            delay = min(delay, self.max_delay)
            
            # Add jitter to prevent thundering herd problem
            if self.jitter:
                # Add random jitter between 0% and 20% of the delay
                jitter_amount = delay * random.uniform(0, 0.2)
                delay += jitter_amount
            
            logger.info(f"⏰ Retry delay for job {job.job_id} (attempt {job.retry_count + 1}): {delay:.2f}s")
            return delay
            
        except Exception as e:
            logger.error(f"❌ Error calculating retry delay for job {job.job_id}: {e}")
            # Fallback to base delay
            return self.base_delay
    
    def increment_retry_count(self, job: ProcessingJob) -> ProcessingJob:
        """
        Increment retry count for job.
        
        Args:
            job: Job to increment retry count
            
        Returns:
            Updated job
        """
        try:
            job.retry_count += 1
            job.updated_at = datetime.utcnow()
            job.status = ProcessingStatus.RETRYING
            
            logger.info(f"🔄 Incremented retry count for job {job.job_id}: {job.retry_count}/{job.max_retries}")
            return job
            
        except Exception as e:
            logger.error(f"❌ Error incrementing retry count for job {job.job_id}: {e}")
            return job
    
    def _is_error_retryable(self, error_type: Type[Exception], error: Exception) -> bool:
        """
        Determine if an error type is retryable based on configuration.
        
        Args:
            error_type: Type of the exception
            error: The actual exception instance
            
        Returns:
            True if error is retryable
        """
        try:
            # Check exact match first
            if error_type in self.retryable_exceptions:
                return self.retryable_exceptions[error_type]
            
            # Check parent classes (inheritance)
            for exception_class, is_retryable in self.retryable_exceptions.items():
                if issubclass(error_type, exception_class):
                    return is_retryable
            
            # Default to not retryable if not found
            return False
            
        except Exception as e:
            logger.error(f"❌ Error checking if {error_type.__name__} is retryable: {e}")
            return False
    
    def get_retry_statistics(self, jobs: list) -> Dict[str, any]:
        """
        Get retry statistics for a list of jobs.
        
        Args:
            jobs: List of processing jobs
            
        Returns:
            Dictionary with retry statistics
        """
        try:
            stats = {
                "total_jobs": len(jobs),
                "jobs_with_retries": 0,
                "total_retry_attempts": 0,
                "max_retries_reached": 0,
                "retry_distribution": {},
                "average_retry_count": 0.0
            }
            
            retry_counts = []
            
            for job in jobs:
                if job.retry_count > 0:
                    stats["jobs_with_retries"] += 1
                    retry_counts.append(job.retry_count)
                    
                    if job.retry_count >= job.max_retries:
                        stats["max_retries_reached"] += 1
                    
                    # Count distribution
                    retry_key = f"{job.retry_count}_retries"
                    stats["retry_distribution"][retry_key] = \
                        stats["retry_distribution"].get(retry_key, 0) + 1
                
                stats["total_retry_attempts"] += job.retry_count
            
            # Calculate average
            if retry_counts:
                stats["average_retry_count"] = sum(retry_counts) / len(retry_counts)
            
            logger.debug(f"📊 Retry statistics: {stats}")
            return stats
            
        except Exception as e:
            logger.error(f"❌ Error generating retry statistics: {e}")
            return {"error": str(e)}
    
    def update_retry_configuration(self, 
                                  base_delay: float = None,
                                  max_delay: float = None,
                                  exponential_base: float = None,
                                  jitter: bool = None) -> None:
        """
        Update retry configuration.
        
        Args:
            base_delay: New base delay in seconds
            max_delay: New maximum delay in seconds  
            exponential_base: New exponential base
            jitter: New jitter setting
        """
        try:
            old_config = {
                "base_delay": self.base_delay,
                "max_delay": self.max_delay,
                "exponential_base": self.exponential_base,
                "jitter": self.jitter
            }
            
            if base_delay is not None:
                self.base_delay = base_delay
            if max_delay is not None:
                self.max_delay = max_delay
            if exponential_base is not None:
                self.exponential_base = exponential_base
            if jitter is not None:
                self.jitter = jitter
            
            new_config = {
                "base_delay": self.base_delay,
                "max_delay": self.max_delay,
                "exponential_base": self.exponential_base,
                "jitter": self.jitter
            }
            
            logger.info(f"🔧 Updated retry configuration: {old_config} → {new_config}")
            
        except Exception as e:
            logger.error(f"❌ Error updating retry configuration: {e}")
            raise
    
    def add_retryable_exception(self, exception_type: Type[Exception], is_retryable: bool) -> None:
        """
        Add or update retryable exception configuration.
        
        Args:
            exception_type: Exception type to configure
            is_retryable: Whether this exception type should be retried
        """
        try:
            old_setting = self.retryable_exceptions.get(exception_type, "not configured")
            self.retryable_exceptions[exception_type] = is_retryable
            
            logger.info(f"🔧 Updated retryable exception {exception_type.__name__}: "
                       f"{old_setting} → {is_retryable}")
            
        except Exception as e:
            logger.error(f"❌ Error adding retryable exception {exception_type.__name__}: {e}")
            raise
