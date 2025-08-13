"""
Resilient Document Processing Service with Cache, Queue, and Recovery mechanisms.
Handles failures gracefully and ensures no work is lost during processing.
"""

import json
import logging
import os
import pickle
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict
from enum import Enum
import hashlib

from app.services.document_processing_service import DocumentProcessingService
from app.services.redis_cache_service import get_redis_cache
from app.core.config import settings

logger = logging.getLogger(__name__)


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


class ResilientDocumentService:
    """
    Document processing service with resilience features:
    - Persistent cache for processed chunks
    - Queue system for retry mechanism
    - Dead letter queue for failed jobs
    - Recovery from partial failures
    """

    def __init__(self, base_service: DocumentProcessingService = None, cache_dir: str = None):
        """Initialize the resilient service"""
        
        # Base service for actual processing
        self.base_service = base_service or DocumentProcessingService()
        
        # Redis cache for chunks, embeddings, and job metadata
        self.cache = get_redis_cache()
        
        # File-based queue and DLQ (for job persistence)
        if cache_dir:
            self.cache_dir = Path(cache_dir)
        else:
            # Use /tmp/ to avoid repo bloat
            import tempfile
            self.cache_dir = Path(tempfile.gettempdir()) / "narada_jobs"
        
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.queue_dir = self.cache_dir / "queue"
        self.dlq_dir = self.cache_dir / "dead_letter_queue"
        
        # Create job tracking directories only
        for directory in [self.queue_dir, self.dlq_dir]:
            directory.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"✅ ResilientDocumentService initialized with Redis cache + job tracking: {self.cache_dir}")

    def _generate_file_hash(self, file_path: str) -> str:
        """Generate a hash for the file to use as cache key"""
        file_path = Path(file_path)
        
        # Combine file path, size, and modification time for hash
        stat = file_path.stat()
        hash_input = f"{file_path.name}_{stat.st_size}_{stat.st_mtime}"
        
        return hashlib.sha256(hash_input.encode()).hexdigest()[:16]

    def _save_job(self, job: ProcessingJob):
        """Save job metadata to Redis cache"""
        job.updated_at = datetime.utcnow()
        
        # Convert dataclass to dict for JSON serialization
        job_dict = asdict(job)
        job_dict['created_at'] = job.created_at.isoformat() if job.created_at else None
        job_dict['updated_at'] = job.updated_at.isoformat() if job.updated_at else None
        job_dict['status'] = job.status.value
        
        # Cache job metadata in Redis
        self.cache.cache_job_metadata(job.job_id, job_dict)

    def _load_job(self, job_id: str) -> Optional[ProcessingJob]:
        """Load job metadata from Redis cache"""
        try:
            job_dict = self.cache.get_job_metadata(job_id)
            if not job_dict:
                return None
            
            # Convert back to ProcessingJob, handling datetime parsing
            if job_dict.get('created_at'):
                job_dict['created_at'] = datetime.fromisoformat(job_dict['created_at'])
            if job_dict.get('updated_at'):
                job_dict['updated_at'] = datetime.fromisoformat(job_dict['updated_at'])
            if job_dict.get('status'):
                job_dict['status'] = ProcessingStatus(job_dict['status'])
            
            return ProcessingJob(**job_dict)
            
        except Exception as e:
            logger.error(f"Failed to load job {job_id}: {e}")
            return None

    def _cache_chunks(self, file_hash: str, chunks: List[Dict[str, Any]]):
        """Cache processed chunks in Redis"""
        self.cache.cache_chunks(file_hash, chunks)

    def _load_cached_chunks(self, file_hash: str) -> Optional[List[Dict[str, Any]]]:
        """Load cached chunks from Redis"""
        return self.cache.get_chunks(file_hash)

    def _cache_embeddings(self, file_hash: str, embeddings: List[List[float]]):
        """Cache generated embeddings in Redis"""
        self.cache.cache_embeddings(file_hash, embeddings)

    def _load_cached_embeddings(self, file_hash: str) -> Optional[List[List[float]]]:
        """Load cached embeddings from Redis"""
        return self.cache.get_embeddings(file_hash)

    def _add_to_queue(self, job: ProcessingJob):
        """Add job to processing queue"""
        queue_file = self.queue_dir / f"{job.job_id}.json"
        
        try:
            job_dict = asdict(job)
            job_dict['created_at'] = job.created_at.isoformat() if job.created_at else None
            job_dict['updated_at'] = job.updated_at.isoformat() if job.updated_at else None
            job_dict['status'] = job.status.value
            
            with open(queue_file, 'w', encoding='utf-8') as f:
                json.dump(job_dict, f, indent=2, ensure_ascii=False)
            
            logger.info(f"📋 Added job {job.job_id} to queue")
        except Exception as e:
            logger.error(f"Failed to add job to queue: {e}")

    def _add_to_dlq(self, job: ProcessingJob, error: str):
        """Add failed job to dead letter queue"""
        job.status = ProcessingStatus.FAILED
        job.error_message = error
        job.updated_at = datetime.utcnow()
        
        dlq_file = self.dlq_dir / f"{job.job_id}.json"
        
        try:
            job_dict = asdict(job)
            job_dict['created_at'] = job.created_at.isoformat() if job.created_at else None
            job_dict['updated_at'] = job.updated_at.isoformat() if job.updated_at else None
            job_dict['status'] = job.status.value
            
            with open(dlq_file, 'w', encoding='utf-8') as f:
                json.dump(job_dict, f, indent=2, ensure_ascii=False)
            
            logger.error(f"💀 Added job {job.job_id} to Dead Letter Queue: {error}")
        except Exception as e:
            logger.error(f"Failed to add job to DLQ: {e}")

    def process_document_resilient(self, file_path: str) -> Dict[str, Any]:
        """
        Process document with full resilience features
        
        Args:
            file_path: Path to the document file
            
        Returns:
            Processing statistics
        """
        start_time = time.time()
        file_path = Path(file_path)
        file_name = file_path.name
        
        # Generate file hash and job ID
        file_hash = self._generate_file_hash(str(file_path))
        job_id = f"{file_hash}_{int(time.time())}"
        
        logger.info(f"🚀 Starting resilient processing: {file_name} (job: {job_id})")
        
        # Create processing job
        job = ProcessingJob(
            job_id=job_id,
            file_path=str(file_path),
            file_name=file_name,
            file_hash=file_hash
        )
        
        try:
            # Save initial job state
            self._save_job(job)
            
            # PHASE 1: Document Processing (with cache)
            job.status = ProcessingStatus.PROCESSING
            self._save_job(job)
            
            # Check for cached chunks first
            cached_chunks = self._load_cached_chunks(file_hash)
            if cached_chunks:
                logger.info(f"📦 Using cached chunks for {file_name}")
                chunks = cached_chunks
            else:
                logger.info(f"🔄 Processing document: {file_name}")
                chunks = self.base_service.process_document(str(file_path))
                
                if not chunks:
                    raise ValueError("No chunks generated from document")
                
                # Cache the chunks immediately
                self._cache_chunks(file_hash, chunks)
                
            job.chunks = chunks
            self._save_job(job)
            
            # PHASE 2: Embedding Generation (with cache and retry)
            logger.info(f"🔄 Generating embeddings for {len(chunks)} chunks")
            
            # Check for cached embeddings
            cached_embeddings = self._load_cached_embeddings(file_hash)
            if cached_embeddings and len(cached_embeddings) == len(chunks):
                logger.info(f"🔗 Using cached embeddings for {file_name}")
                embeddings = cached_embeddings
            else:
                # Generate embeddings with retry logic
                embeddings = self._generate_embeddings_with_retry(job, chunks)
                
                # Cache embeddings immediately after successful generation
                self._cache_embeddings(file_hash, embeddings)
            
            job.embeddings = embeddings
            self._save_job(job)
            
            # PHASE 3: Vector Store Storage
            logger.info(f"💾 Adding to vector store")
            self.base_service.vector_store.add_documents(chunks, embeddings)
            
            # Mark as completed
            job.status = ProcessingStatus.COMPLETED
            processing_time = time.time() - start_time
            
            # Generate statistics (matching base service format)
            stats = {
                "job_id": job_id,
                "file_name": file_name,
                "file_hash": file_hash,
                "chunks_created": len(chunks),
                "processing_time_seconds": round(processing_time, 2),
                "average_chunk_length": round(sum(len(c["page_content"]) for c in chunks) / len(chunks)),
                "content_types": list(set(c["metadata"]["content_type"] for c in chunks)),
                "total_pages": len(set(page for c in chunks for page in c["metadata"].get("pages", []))),
                "has_tables": any(c["metadata"]["has_tables"] for c in chunks),
                "has_formulas": any(c["metadata"]["has_formulas"] for c in chunks),
                "used_cached_chunks": cached_chunks is not None,
                "used_cached_embeddings": cached_embeddings is not None,
                "cache_used": cached_chunks is not None or cached_embeddings is not None,
                "retry_count": job.retry_count,
                "status": "completed"
            }
            
            job.processing_stats = stats
            self._save_job(job)
            
            logger.info(f"✅ Resilient processing completed: {file_name} in {processing_time:.2f}s")
            return stats
            
        except Exception as e:
            error_msg = f"Processing failed: {str(e)}"
            logger.error(f"❌ {error_msg}")
            
            # Add to DLQ if max retries exceeded
            if job.retry_count >= job.max_retries:
                self._add_to_dlq(job, error_msg)
            else:
                # Add to retry queue
                job.status = ProcessingStatus.RETRYING
                job.retry_count += 1
                job.error_message = error_msg
                self._save_job(job)
                self._add_to_queue(job)
            
            raise

    def _generate_embeddings_with_retry(self, job: ProcessingJob, chunks: List[Dict[str, Any]]) -> List[List[float]]:
        """Generate embeddings with retry mechanism"""
        texts = [chunk['page_content'] for chunk in chunks]
        max_retries = 3
        retry_delay = 30  # seconds
        
        for attempt in range(max_retries + 1):
            try:
                logger.info(f"🔄 Embedding attempt {attempt + 1}/{max_retries + 1} for job {job.job_id}")
                embeddings = self.base_service._embeddings.embed_documents(texts)
                return embeddings
                
            except Exception as e:
                error_msg = str(e)
                logger.error(f"❌ Embedding attempt {attempt + 1} failed: {error_msg}")
                
                # If it's a rate limit error and we have retries left
                if attempt < max_retries and ("429" in error_msg or "rate" in error_msg.lower()):
                    delay = retry_delay * (2 ** attempt)  # Exponential backoff
                    logger.warning(f"⏳ Rate limited, waiting {delay}s before retry...")
                    time.sleep(delay)
                    continue
                else:
                    # Final failure
                    raise e

    def process_retry_queue(self) -> Dict[str, Any]:
        """Process jobs from the retry queue"""
        queue_files = list(self.queue_dir.glob("*.json"))
        
        if not queue_files:
            logger.info("📋 No jobs in retry queue")
            return {"processed": 0, "failed": 0, "queued": 0}
        
        logger.info(f"📋 Processing {len(queue_files)} jobs from retry queue")
        
        processed = 0
        failed = 0
        
        for queue_file in queue_files:
            try:
                # Load job from queue
                with open(queue_file, 'r', encoding='utf-8') as f:
                    job_dict = json.load(f)
                
                job_id = job_dict['job_id']
                logger.info(f"🔄 Retrying job: {job_id}")
                
                # Attempt to process
                result = self.process_document_resilient(job_dict['file_path'])
                
                # Success - remove from queue
                queue_file.unlink()
                processed += 1
                logger.info(f"✅ Successfully retried job: {job_id}")
                
            except Exception as e:
                failed += 1
                logger.error(f"❌ Failed to retry job: {e}")
        
        remaining = len(list(self.queue_dir.glob("*.json")))
        
        stats = {
            "processed": processed,
            "failed": failed, 
            "queued": remaining
        }
        
        logger.info(f"📋 Retry queue processing complete: {stats}")
        return stats

    def get_processing_stats(self) -> Dict[str, Any]:
        """Get comprehensive processing statistics"""
        try:
            # Get Redis cache stats
            cache_stats = self.cache.get_cache_stats()
            
            # Count job files
            queued_jobs = len(list(self.queue_dir.glob("*.json")))
            dlq_jobs = len(list(self.dlq_dir.glob("*.json")))
            
            return {
                "cache_type": cache_stats.get("type", "unknown"),
                "cache_connected": cache_stats.get("connected", False),
                "cache_keys": cache_stats.get("narada_keys", 0),
                "memory_usage": cache_stats.get("memory_usage", "N/A"),
                "queued_jobs": queued_jobs,
                "dlq_jobs": dlq_jobs,
                "job_tracking_dir": str(self.cache_dir)
            }
        except Exception as e:
            logger.error(f"Failed to get stats: {e}")
            return {}

    def cleanup_old_cache(self, days: int = 7):
        """Clean up old queue files (Redis has TTL for automatic cleanup)"""
        cutoff_time = time.time() - (days * 24 * 60 * 60)
        cleaned = 0
        
        # Clean up old job queue and DLQ files
        for cache_dir in [self.queue_dir, self.dlq_dir]:
            for cache_file in cache_dir.glob("*.json"):
                if cache_file.stat().st_mtime < cutoff_time:
                    cache_file.unlink()
                    cleaned += 1
        
        logger.info(f"🧹 Cleaned up {cleaned} old job files (older than {days} days)")
        logger.info("ℹ️ Redis cache cleanup is automatic via TTL")
        return cleaned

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
