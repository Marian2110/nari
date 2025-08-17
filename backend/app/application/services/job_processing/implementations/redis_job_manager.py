"""
Redis Job Manager - Single responsibility for managing processing jobs
"""

import logging
import hashlib
import uuid
from pathlib import Path
from typing import List, Optional
from datetime import datetime, timedelta

from app.application.interfaces.job_processing_interfaces import (
    IJobManager, ProcessingJob, ProcessingStatus
)
from app.infrastructure.cache.redis_cache_service import get_redis_cache

logger = logging.getLogger(__name__)


class RedisJobManager(IJobManager):
    """
    Redis-based job manager implementation.
    
    Single Responsibility: Manage processing jobs lifecycle using Redis storage.
    No dependencies on queues, caches, or retry logic.
    """
    
    def __init__(self, redis_cache=None):
        """
        Initialize Redis job manager.
        
        Args:
            redis_cache: Redis cache service (optional, will create if not provided)
        """
        self.redis_cache = redis_cache or get_redis_cache()
        self.job_prefix = "job:metadata:"
        self.status_prefix = "job:status:"
        
        logger.info("✅ RedisJobManager initialized")
    
    def create_job(self, file_path: str) -> ProcessingJob:
        """
        Create a new processing job.
        
        Args:
            file_path: Path to the document file
            
        Returns:
            Created processing job
        """
        file_path = Path(file_path)
        
        # Generate unique job ID
        job_id = str(uuid.uuid4())
        
        # Generate file hash for caching
        file_hash = self._generate_file_hash(file_path)
        
        # Create job
        job = ProcessingJob(
            job_id=job_id,
            file_path=str(file_path),
            file_name=file_path.name,
            file_hash=file_hash,
            status=ProcessingStatus.PENDING,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
        # Save immediately
        self.save_job(job)
        
        logger.info(f"📋 Created job {job_id} for file: {file_path.name}")
        return job
    
    def save_job(self, job: ProcessingJob) -> None:
        """
        Save job state to Redis.
        
        Args:
            job: Processing job to save
        """
        job.updated_at = datetime.utcnow()
        
        try:
            # Convert job to dict for Redis storage
            job_dict = {
                "job_id": job.job_id,
                "file_path": job.file_path,
                "file_name": job.file_name,
                "file_hash": job.file_hash,
                "status": job.status.value,
                "created_at": job.created_at.isoformat() if job.created_at else None,
                "updated_at": job.updated_at.isoformat() if job.updated_at else None,
                "retry_count": job.retry_count,
                "max_retries": job.max_retries,
                "error_message": job.error_message,
                "processing_stats": job.processing_stats
            }
            
            # Remove None values
            job_dict = {k: v for k, v in job_dict.items() if v is not None}
            
            # Save to Redis
            self.redis_cache.cache_job_metadata(job.job_id, job_dict)
            
            # Also maintain status index for quick lookups
            status_key = f"{self.status_prefix}{job.status.value}"
            self.redis_cache.redis_client.sadd(status_key, job.job_id)
            
            logger.debug(f"💾 Saved job {job.job_id} with status {job.status.value}")
            
        except Exception as e:
            logger.error(f"❌ Failed to save job {job.job_id}: {e}")
            raise
    
    def load_job(self, job_id: str) -> Optional[ProcessingJob]:
        """
        Load job by ID from Redis.
        
        Args:
            job_id: Job identifier
            
        Returns:
            Processing job or None if not found
        """
        try:
            job_dict = self.redis_cache.get_job_metadata(job_id)
            if not job_dict:
                return None
            
            # Convert back to ProcessingJob
            job = ProcessingJob(
                job_id=job_dict["job_id"],
                file_path=job_dict["file_path"],
                file_name=job_dict["file_name"],
                file_hash=job_dict["file_hash"],
                status=ProcessingStatus(job_dict["status"]),
                created_at=datetime.fromisoformat(job_dict["created_at"]) if job_dict.get("created_at") else None,
                updated_at=datetime.fromisoformat(job_dict["updated_at"]) if job_dict.get("updated_at") else None,
                retry_count=job_dict.get("retry_count", 0),
                max_retries=job_dict.get("max_retries", 3),
                error_message=job_dict.get("error_message"),
                processing_stats=job_dict.get("processing_stats")
            )
            
            logger.debug(f"📖 Loaded job {job_id} with status {job.status.value}")
            return job
            
        except Exception as e:
            logger.error(f"❌ Failed to load job {job_id}: {e}")
            return None
    
    def get_jobs_by_status(self, status: ProcessingStatus) -> List[ProcessingJob]:
        """
        Get all jobs with specific status.
        
        Args:
            status: Job status to filter by
            
        Returns:
            List of jobs with the status
        """
        try:
            status_key = f"{self.status_prefix}{status.value}"
            job_ids = self.redis_cache.redis_client.smembers(status_key)
            
            jobs = []
            for job_id in job_ids:
                job = self.load_job(job_id.decode())
                if job and job.status == status:  # Double-check status
                    jobs.append(job)
            
            logger.debug(f"📋 Found {len(jobs)} jobs with status {status.value}")
            return jobs
            
        except Exception as e:
            logger.error(f"❌ Failed to get jobs by status {status.value}: {e}")
            return []
    
    def update_job_status(self, job_id: str, new_status: ProcessingStatus, error_message: str = None) -> bool:
        """
        Update job status efficiently.
        
        Args:
            job_id: Job identifier
            new_status: New job status
            error_message: Optional error message
            
        Returns:
            True if update successful
        """
        try:
            job = self.load_job(job_id)
            if not job:
                logger.warning(f"⚠️ Job {job_id} not found for status update")
                return False
            
            old_status = job.status
            
            # Remove from old status index
            old_status_key = f"{self.status_prefix}{old_status.value}"
            self.redis_cache.redis_client.srem(old_status_key, job_id)
            
            # Update job
            job.status = new_status
            job.updated_at = datetime.utcnow()
            if error_message:
                job.error_message = error_message
            
            # Save updated job
            self.save_job(job)
            
            logger.info(f"🔄 Updated job {job_id} status: {old_status.value} → {new_status.value}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to update job {job_id} status: {e}")
            return False
    
    def get_job_statistics(self) -> dict:
        """
        Get job management statistics.
        
        Returns:
            Dictionary with job statistics
        """
        try:
            stats = {
                "total_jobs": 0,
                "by_status": {}
            }
            
            for status in ProcessingStatus:
                jobs = self.get_jobs_by_status(status)
                count = len(jobs)
                stats["by_status"][status.value] = count
                stats["total_jobs"] += count
            
            logger.debug(f"📊 Job statistics: {stats}")
            return stats
            
        except Exception as e:
            logger.error(f"❌ Failed to get job statistics: {e}")
            return {"error": str(e)}
    
    def cleanup_completed_jobs(self, older_than_hours: int = 24) -> int:
        """
        Clean up completed jobs older than specified hours.
        
        Args:
            older_than_hours: Remove jobs completed more than this many hours ago
            
        Returns:
            Number of jobs cleaned up
        """
        try:
            completed_jobs = self.get_jobs_by_status(ProcessingStatus.COMPLETED)
            
            cutoff_time = datetime.utcnow() - timedelta(hours=older_than_hours)
            jobs_to_remove = []
            
            for job in completed_jobs:
                if job.updated_at and job.updated_at < cutoff_time:
                    jobs_to_remove.append(job)
            
            removed_count = 0
            for job in jobs_to_remove:
                try:
                    # Remove from status index
                    status_key = f"{self.status_prefix}{ProcessingStatus.COMPLETED.value}"
                    self.redis_cache.redis_client.srem(status_key, job.job_id)
                    
                    # Remove job metadata
                    self.redis_cache.redis_client.delete(f"{self.job_prefix}{job.job_id}")
                    
                    removed_count += 1
                    
                except Exception as e:
                    logger.warning(f"⚠️ Failed to remove job {job.job_id}: {e}")
            
            logger.info(f"🧹 Cleaned up {removed_count} completed jobs older than {older_than_hours}h")
            return removed_count
            
        except Exception as e:
            logger.error(f"❌ Failed to cleanup completed jobs: {e}")
            return 0
    
    def _generate_file_hash(self, file_path: Path) -> str:
        """
        Generate a hash for the file to use as cache key.
        
        Args:
            file_path: Path to the file
            
        Returns:
            File hash string
        """
        try:
            stat = file_path.stat()
            hash_input = f"{file_path.name}_{stat.st_size}_{stat.st_mtime}"
            return hashlib.sha256(hash_input.encode()).hexdigest()[:16]
        except Exception as e:
            logger.warning(f"⚠️ Failed to generate file hash for {file_path}: {e}")
            # Fallback to filename hash
            return hashlib.sha256(str(file_path).encode()).hexdigest()[:16]
