"""
File Processing Queue - Single responsibility for job queue management
"""

import json
import logging
import os
import tempfile
from pathlib import Path
from typing import List, Optional
from datetime import datetime
from dataclasses import asdict

from app.application.interfaces.job_processing_interfaces import (
    IProcessingQueue, ProcessingJob, ProcessingStatus
)

logger = logging.getLogger(__name__)


class FileProcessingQueue(IProcessingQueue):
    """
    File-based processing queue implementation.
    
    Single Responsibility: Manage job queues using file system storage.
    No dependencies on Redis, job management, or caching.
    """
    
    def __init__(self, base_dir: str = None):
        """
        Initialize file processing queue.
        
        Args:
            base_dir: Base directory for queue files (optional, will use temp if not provided)
        """
        if base_dir:
            self.base_dir = Path(base_dir)
        else:
            self.base_dir = Path(tempfile.gettempdir()) / "narada_job_queues"
        
        # Create directories
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.queue_dir = self.base_dir / "processing_queue"
        self.dlq_dir = self.base_dir / "dead_letter_queue"
        self.processing_dir = self.base_dir / "currently_processing"
        
        for directory in [self.queue_dir, self.dlq_dir, self.processing_dir]:
            directory.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"✅ FileProcessingQueue initialized (base_dir: {self.base_dir})")
    
    def enqueue(self, job: ProcessingJob) -> None:
        """
        Add job to processing queue.
        
        Args:
            job: Job to queue
        """
        try:
            # Create queue file with timestamp for ordering
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S_%f")
            queue_file = self.queue_dir / f"{timestamp}_{job.job_id}.json"
            
            # Convert job to dict for JSON serialization
            job_dict = self._job_to_dict(job)
            
            # Write to queue file
            with open(queue_file, 'w', encoding='utf-8') as f:
                json.dump(job_dict, f, indent=2, ensure_ascii=False)
            
            logger.info(f"📋 Enqueued job {job.job_id} to processing queue")
            
        except Exception as e:
            logger.error(f"❌ Failed to enqueue job {job.job_id}: {e}")
            raise
    
    def dequeue(self) -> Optional[ProcessingJob]:
        """
        Get next job from queue (FIFO).
        
        Returns:
            Next job or None if queue is empty
        """
        try:
            # Get all queue files sorted by name (timestamp)
            queue_files = sorted(self.queue_dir.glob("*.json"))
            
            if not queue_files:
                return None
            
            # Get the oldest file (FIFO)
            oldest_file = queue_files[0]
            
            # Read job from file
            with open(oldest_file, 'r', encoding='utf-8') as f:
                job_dict = json.load(f)
            
            job = self._dict_to_job(job_dict)
            
            # Move to processing directory
            processing_file = self.processing_dir / oldest_file.name
            oldest_file.rename(processing_file)
            
            logger.info(f"📤 Dequeued job {job.job_id} from processing queue")
            return job
            
        except Exception as e:
            logger.error(f"❌ Failed to dequeue job: {e}")
            return None
    
    def add_to_dead_letter_queue(self, job: ProcessingJob, error: str) -> None:
        """
        Add failed job to dead letter queue.
        
        Args:
            job: Failed job
            error: Error description
        """
        try:
            # Update job status and error
            job.status = ProcessingStatus.FAILED
            job.error_message = error
            job.updated_at = datetime.utcnow()
            
            # Create DLQ file with timestamp
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S_%f")
            dlq_file = self.dlq_dir / f"{timestamp}_{job.job_id}_failed.json"
            
            # Convert job to dict
            job_dict = self._job_to_dict(job)
            
            # Write to DLQ file
            with open(dlq_file, 'w', encoding='utf-8') as f:
                json.dump(job_dict, f, indent=2, ensure_ascii=False)
            
            # Remove from processing directory if exists
            processing_files = list(self.processing_dir.glob(f"*_{job.job_id}.json"))
            for pf in processing_files:
                try:
                    pf.unlink()
                except Exception as cleanup_error:
                    logger.warning(f"⚠️ Failed to cleanup processing file {pf}: {cleanup_error}")
            
            logger.error(f"💀 Added job {job.job_id} to Dead Letter Queue: {error}")
            
        except Exception as e:
            logger.error(f"❌ Failed to add job {job.job_id} to DLQ: {e}")
            raise
    
    def get_queue_size(self) -> int:
        """
        Get current queue size.
        
        Returns:
            Number of jobs in queue
        """
        try:
            queue_files = list(self.queue_dir.glob("*.json"))
            return len(queue_files)
        except Exception as e:
            logger.error(f"❌ Failed to get queue size: {e}")
            return 0
    
    def get_dead_letter_queue_size(self) -> int:
        """
        Get dead letter queue size.
        
        Returns:
            Number of jobs in dead letter queue
        """
        try:
            dlq_files = list(self.dlq_dir.glob("*.json"))
            return len(dlq_files)
        except Exception as e:
            logger.error(f"❌ Failed to get DLQ size: {e}")
            return 0
    
    def get_processing_queue_size(self) -> int:
        """
        Get currently processing queue size.
        
        Returns:
            Number of jobs currently being processed
        """
        try:
            processing_files = list(self.processing_dir.glob("*.json"))
            return len(processing_files)
        except Exception as e:
            logger.error(f"❌ Failed to get processing queue size: {e}")
            return 0
    
    def complete_job(self, job: ProcessingJob) -> None:
        """
        Mark job as completed and remove from processing queue.
        
        Args:
            job: Completed job
        """
        try:
            # Remove from processing directory
            processing_files = list(self.processing_dir.glob(f"*_{job.job_id}.json"))
            
            removed_count = 0
            for pf in processing_files:
                try:
                    pf.unlink()
                    removed_count += 1
                except Exception as cleanup_error:
                    logger.warning(f"⚠️ Failed to remove processing file {pf}: {cleanup_error}")
            
            if removed_count > 0:
                logger.info(f"✅ Completed job {job.job_id} (removed {removed_count} processing files)")
            else:
                logger.warning(f"⚠️ No processing files found for completed job {job.job_id}")
            
        except Exception as e:
            logger.error(f"❌ Failed to complete job {job.job_id}: {e}")
            raise
    
    def requeue_job(self, job: ProcessingJob) -> None:
        """
        Requeue a job for retry.
        
        Args:
            job: Job to requeue
        """
        try:
            # Remove from processing directory first
            processing_files = list(self.processing_dir.glob(f"*_{job.job_id}.json"))
            for pf in processing_files:
                try:
                    pf.unlink()
                except Exception:
                    pass
            
            # Update job status
            job.status = ProcessingStatus.PENDING
            job.updated_at = datetime.utcnow()
            
            # Add back to main queue
            self.enqueue(job)
            
            logger.info(f"🔄 Requeued job {job.job_id} for retry")
            
        except Exception as e:
            logger.error(f"❌ Failed to requeue job {job.job_id}: {e}")
            raise
    
    def get_queue_statistics(self) -> dict:
        """
        Get queue statistics.
        
        Returns:
            Dictionary with queue statistics
        """
        try:
            return {
                "queue_size": self.get_queue_size(),
                "dead_letter_queue_size": self.get_dead_letter_queue_size(),
                "processing_queue_size": self.get_processing_queue_size(),
                "queue_directory": str(self.queue_dir),
                "dlq_directory": str(self.dlq_dir),
                "processing_directory": str(self.processing_dir),
                "total_active_jobs": self.get_queue_size() + self.get_processing_queue_size()
            }
        except Exception as e:
            logger.error(f"❌ Failed to get queue statistics: {e}")
            return {"error": str(e)}
    
    def list_dead_letter_jobs(self) -> List[ProcessingJob]:
        """
        List all jobs in dead letter queue.
        
        Returns:
            List of failed jobs
        """
        try:
            dlq_files = sorted(self.dlq_dir.glob("*.json"))
            dead_jobs = []
            
            for dlq_file in dlq_files:
                try:
                    with open(dlq_file, 'r', encoding='utf-8') as f:
                        job_dict = json.load(f)
                    
                    job = self._dict_to_job(job_dict)
                    dead_jobs.append(job)
                    
                except Exception as file_error:
                    logger.warning(f"⚠️ Failed to read DLQ file {dlq_file}: {file_error}")
                    continue
            
            logger.info(f"📋 Found {len(dead_jobs)} jobs in dead letter queue")
            return dead_jobs
            
        except Exception as e:
            logger.error(f"❌ Failed to list dead letter jobs: {e}")
            return []
    
    def clear_dead_letter_queue(self) -> int:
        """
        Clear all jobs from dead letter queue.
        
        Returns:
            Number of jobs cleared
        """
        try:
            dlq_files = list(self.dlq_dir.glob("*.json"))
            
            cleared_count = 0
            for dlq_file in dlq_files:
                try:
                    dlq_file.unlink()
                    cleared_count += 1
                except Exception as file_error:
                    logger.warning(f"⚠️ Failed to remove DLQ file {dlq_file}: {file_error}")
            
            logger.info(f"🧹 Cleared {cleared_count} jobs from dead letter queue")
            return cleared_count
            
        except Exception as e:
            logger.error(f"❌ Failed to clear dead letter queue: {e}")
            return 0
    
    def _job_to_dict(self, job: ProcessingJob) -> dict:
        """Convert ProcessingJob to dictionary for JSON serialization."""
        job_dict = asdict(job)
        job_dict['created_at'] = job.created_at.isoformat() if job.created_at else None
        job_dict['updated_at'] = job.updated_at.isoformat() if job.updated_at else None
        job_dict['status'] = job.status.value
        return job_dict
    
    def _dict_to_job(self, job_dict: dict) -> ProcessingJob:
        """Convert dictionary to ProcessingJob."""
        # Convert datetime strings back to datetime objects
        if job_dict.get('created_at'):
            job_dict['created_at'] = datetime.fromisoformat(job_dict['created_at'])
        if job_dict.get('updated_at'):
            job_dict['updated_at'] = datetime.fromisoformat(job_dict['updated_at'])
        if job_dict.get('status'):
            job_dict['status'] = ProcessingStatus(job_dict['status'])
        
        return ProcessingJob(**job_dict)
