import os
import shutil
from typing import List, Optional

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, Query, BackgroundTasks
from fastapi.responses import JSONResponse, FileResponse

from app.application.services.resilient_document_service import ResilientDocumentService
from app.core.dependencies import get_blob_sync_service, get_resilient_document_service, ResilientDocumentServiceDep, \
    DocumentQueryServiceDep
from app.infrastructure.storage.blob_sync_service import BlobSyncService

router = APIRouter(tags=["documents"])


# ===== HELPER FUNCTIONS =====

async def get_cache_size_async(cache_dir_path):
    """Async function to calculate cache directory size without blocking"""
    import asyncio
    from pathlib import Path
    import os
    
    def calculate_size_sync(path):
        """Synchronous calculation function to run in thread pool"""
        try:
            cache_dir = Path(path)
            if not cache_dir.exists():
                return {"path": str(cache_dir), "size_mb": 0, "file_count": 0}
            
            total_size = 0
            file_count = 0
            
            # Use os.walk for better performance on large directories
            for root, dirs, files in os.walk(cache_dir):
                for file in files:
                    file_path = os.path.join(root, file)
                    try:
                        total_size += os.path.getsize(file_path)
                        file_count += 1
                    except (OSError, IOError):
                        # Skip files that can't be accessed
                        continue
            
            return {
                "path": str(cache_dir),
                "size_mb": round(total_size / (1024 * 1024), 2),
                "file_count": file_count
            }
        except Exception as e:
            return {"path": str(cache_dir_path), "size_mb": 0, "file_count": 0, "error": str(e)}
    
    # Run the calculation in a thread pool to avoid blocking
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(None, calculate_size_sync, cache_dir_path)
    return result

def _create_temp_directory() -> str:
    """Create temporary directory for document uploads"""
    temp_dir = "data/temp_documents"
    os.makedirs(temp_dir, exist_ok=True)
    return temp_dir


def _save_uploaded_file(file: UploadFile, temp_dir: str) -> str:
    """Save uploaded file to temporary directory"""
    file_path = os.path.join(temp_dir, file.filename)
    with open(file_path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    return file_path


def _cleanup_temp_file(file_path: str) -> None:
    """Remove temporary file if it exists"""
    if os.path.exists(file_path):
        os.remove(file_path)


# Dependency for the resilient service is now handled in app/dependencies.py


def _process_single_document(file: UploadFile, document_service: ResilientDocumentService) -> dict:
    """Process a single document with resilient service and return detailed stats"""
    import logging
    temp_dir = _create_temp_directory()
    file_path = None

    try:
        file_path = _save_uploaded_file(file, temp_dir)

        # PHASE 1: Process document with resilient service
        try:
            stats = document_service.process_document_resilient(file_path)
        except ValueError as ve:
            # Check if this is a duplicate document error
            error_msg = str(ve)
            if "already exists" in error_msg:
                logging.warning(f"⚠️ Duplicate document detected: '{file.filename}' - {error_msg}")
                return {"success": False, "filename": file.filename, "error": error_msg, "error_type": "duplicate"}
            else:
                # Other ValueError (validation, format issues, etc.)
                logging.error(f"❌ Document validation error for '{file.filename}': {error_msg}")
                return {"success": False, "filename": file.filename, "error": error_msg, "error_type": "validation"}
        
        # Check if resilient processor returned a failed status (e.g., for duplicates)
        if isinstance(stats, dict) and stats.get("status") == "permanently_failed":
            error_msg = stats.get("error", "Processing failed")
            if "already exists" in error_msg.lower():
                logging.warning(f"⚠️ Duplicate document detected via resilient processor: '{file.filename}' - {error_msg}")
                return {"success": False, "filename": file.filename, "error": error_msg, "error_type": "duplicate"}
            else:
                logging.error(f"❌ Document processing failed permanently: '{file.filename}' - {error_msg}")
                return {"success": False, "filename": file.filename, "error": error_msg, "error_type": "system"}

        # PHASE 2: Upload to blob storage (ONLY if document processing was successful)
        logging.info(f"📤 Uploading '{file.filename}' to Azure Blob Storage")
        upload_success = document_service.upload_blob(file_path, file.filename)

        if upload_success:
            logging.info(f"✅ Successfully uploaded '{file.filename}' to blob storage")
            stats["uploaded_to_blob"] = True
        else:
            logging.warning(f"⚠️ Failed to upload '{file.filename}' to blob storage - download will not work")
            stats["uploaded_to_blob"] = False

        stats["success"] = True
        return stats

    except Exception as e:
        error_msg = str(e)
        logging.error(f"❌ Unexpected error processing '{file.filename}': {error_msg}")
        return {"success": False, "filename": file.filename, "error": error_msg, "error_type": "system"}
    finally:
        if file_path:
            _cleanup_temp_file(file_path)


# Global job storage for tracking processing status
processing_jobs = {}

# Auto-cleanup configuration
AUTO_CLEANUP_ENABLED = True
AUTO_CLEANUP_INTERVAL_HOURS = 1  # Cleanup jobs older than 1 hour
cleanup_task_started = False


def _process_documents_background(job_id: str, files_data: list, document_service: ResilientDocumentService):
    """Background task to process documents without blocking the main thread"""
    import logging

    processing_jobs[job_id] = {
        "status": "processing",
        "total_files": len(files_data),
        "processed_files": 0,
        "results": [],
        "errors": [],
        "started_at": __import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat()
    }

    try:
        for i, file_info in enumerate(files_data, 1):
            # Update progress
            processing_jobs[job_id]["current_file"] = file_info["filename"]
            processing_jobs[job_id]["processed_files"] = i - 1

            logging.info(f"📄 Background processing {i}/{len(files_data)}: '{file_info['filename']}'")

            # Recreate UploadFile-like object from saved data
            class MockUploadFile:
                def __init__(self, filename, content, size):
                    self.filename = filename
                    self.size = size
                    self._content = content

                @property
                def file(self):
                    from io import BytesIO
                    return BytesIO(self._content)

            mock_file = MockUploadFile(file_info["filename"], file_info["content"], file_info["size"])
            result = _process_single_document(mock_file, document_service)

            if result["success"]:
                file_stats = {
                    "filename": result.get("file_name", file_info["filename"]),
                    "chunks_created": result.get("chunks_created", 0),
                    "processing_time": result.get("processing_time_seconds", result.get("processing_time", 0)),
                    "content_types": result.get("content_types", []),
                    "has_tables": result.get("has_tables", False),
                    "has_formulas": result.get("has_formulas", False),
                    "total_pages": result.get("total_pages", 0),
                    "cache_used": result.get("cache_used", False)
                }
                processing_jobs[job_id]["results"].append(file_stats)
                logging.info(
                    f"✅ Background file {i}/{len(files_data)} processed: '{result.get('file_name', file_info['filename'])}' → {result.get('chunks_created', 0)} chunks")
            else:
                error_info = {"filename": result["filename"], "error": result["error"]}
                if result.get("error_type") == "duplicate":
                    error_info["error_type"] = "duplicate"
                processing_jobs[job_id]["errors"].append(error_info)
                
                if result.get("error_type") == "duplicate":
                    logging.warning(
                        f"⚠️ Background file {i}/{len(files_data)} skipped (duplicate): '{result['filename']}' - {result['error']}")
                else:
                    logging.error(
                        f"❌ Background file {i}/{len(files_data)} failed: '{result['filename']}' - {result['error']}")

        # Improved error handling: differentiate between duplicates and critical system errors
        successful_count = len(processing_jobs[job_id]["results"])
        failed_count = len(processing_jobs[job_id]["errors"])
        
        # Analyze error types - treat ALL errors (including duplicates) as failures
        duplicate_errors = [e for e in processing_jobs[job_id]["errors"] if e.get("error_type") == "duplicate"]
        critical_errors = [e for e in processing_jobs[job_id]["errors"] if e.get("error_type") != "duplicate"]
        
        if critical_errors:
            # Critical errors (API keys, connectivity, system issues) = job failure
            processing_jobs[job_id]["status"] = "failed"
            error_details = critical_errors[0]
            processing_jobs[job_id]["error"] = error_details.get("error", "Processing failed")
            processing_jobs[job_id]["error_type"] = "critical"
            logging.error(f"❌ Job {job_id} failed due to critical errors: {len(critical_errors)} critical, {len(duplicate_errors)} duplicates, {successful_count} successful")
        elif duplicate_errors and successful_count == 0:
            # Only duplicates and no successful processing = job failure due to duplicates
            processing_jobs[job_id]["status"] = "failed"
            error_details = duplicate_errors[0]
            processing_jobs[job_id]["error"] = error_details.get("error", "Document already exists")
            processing_jobs[job_id]["error_type"] = "duplicate"
            logging.error(f"❌ Job {job_id} failed - all documents were duplicates: {len(duplicate_errors)} duplicates, 0 new documents processed")
        elif duplicate_errors and successful_count > 0:
            # Mixed results: some successful, some duplicates = partial failure
            processing_jobs[job_id]["status"] = "failed"
            error_details = duplicate_errors[0]
            processing_jobs[job_id]["error"] = f"Partial failure: {len(duplicate_errors)} document(s) were duplicates, {successful_count} processed successfully"
            processing_jobs[job_id]["error_type"] = "partial_duplicate"
            logging.error(f"❌ Job {job_id} failed due to partial duplicates: {successful_count} successful, {len(duplicate_errors)} duplicates")
        else:
            # All files successful, no duplicates
            processing_jobs[job_id]["status"] = "completed"
            logging.info(f"✅ Job {job_id} completed successfully: {successful_count} files processed")
        
        processing_jobs[job_id]["processed_files"] = len(files_data)
        processing_jobs[job_id]["completed_at"] = __import__('datetime').datetime.now(
            __import__('datetime').timezone.utc).isoformat()

        logging.info(
            f"✅ Background processing completed for job {job_id}: {len(processing_jobs[job_id]['results'])} successful, {len(processing_jobs[job_id]['errors'])} failed")

    except Exception as e:
        processing_jobs[job_id]["status"] = "failed"
        processing_jobs[job_id]["error"] = str(e)
        processing_jobs[job_id]["completed_at"] = __import__('datetime').datetime.now(
            __import__('datetime').timezone.utc).isoformat()
        logging.error(f"❌ Background processing failed for job {job_id}: {e}")


def _start_auto_cleanup_task(background_tasks: BackgroundTasks):
    """Start the auto-cleanup task if not already started"""
    global cleanup_task_started
    if not cleanup_task_started and AUTO_CLEANUP_ENABLED:
        background_tasks.add_task(_auto_cleanup_jobs_periodically)
        cleanup_task_started = True
        import logging
        logging.info(f"🧹 Started auto-cleanup task for jobs older than {AUTO_CLEANUP_INTERVAL_HOURS} hour(s)")


async def _auto_cleanup_jobs_periodically():
    """Background task that runs periodically to clean up old completed jobs"""
    import asyncio
    import logging
    from datetime import datetime, timezone

    while True:
        try:
            # Wait for the cleanup interval (convert hours to seconds)
            await asyncio.sleep(AUTO_CLEANUP_INTERVAL_HOURS * 3600)

            # Get current time
            now = datetime.now(timezone.utc)
            jobs_to_remove = []

            # Find jobs older than cleanup interval
            for job_id, job_info in processing_jobs.items():
                if job_info["status"] in ["completed", "failed"]:
                    completed_at = job_info.get("completed_at")
                    if completed_at:
                        try:
                            completed_time = datetime.fromisoformat(completed_at.replace("Z", "+00:00"))
                            age_hours = (now - completed_time).total_seconds() / 3600

                            if age_hours >= AUTO_CLEANUP_INTERVAL_HOURS:
                                jobs_to_remove.append(job_id)
                        except Exception as e:
                            logging.warning(f"⚠️ Failed to parse completion time for job {job_id}: {e}")
                            # If we can't parse the time, clean up jobs older than 24 hours from start
                            started_at = job_info.get("started_at")
                            if started_at:
                                try:
                                    started_time = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
                                    age_hours = (now - started_time).total_seconds() / 3600
                                    if age_hours >= 24:  # Clean up very old jobs
                                        jobs_to_remove.append(job_id)
                                except Exception:
                                    jobs_to_remove.append(job_id)  # Clean up if we can't parse anything

            # Remove old jobs
            if jobs_to_remove:
                for job_id in jobs_to_remove:
                    job_status = processing_jobs[job_id].get("status", "unknown")
                    del processing_jobs[job_id]
                    logging.info(f"🧹 Auto-cleaned up {job_status} job {job_id}")

                logging.info(f"🧹 Auto-cleanup completed: removed {len(jobs_to_remove)} old jobs")
            else:
                logging.debug("🧹 Auto-cleanup: no old jobs to remove")

        except Exception as e:
            logging.error(f"❌ Auto-cleanup task failed: {e}")
            # Continue running even if there's an error


@router.post("/documents/upload")
async def upload_documents(
        document_service: ResilientDocumentServiceDep,
        files: List[UploadFile] = File(...),
        background_tasks: BackgroundTasks = BackgroundTasks()
):
    """
    Smart document upload endpoint with integrated resilience and automatic batch processing.
    
    Now processes documents in the background to avoid blocking the main thread!
    
    Features:
    - Non-blocking background processing - API remains responsive
    - Handles both single file and multiple file uploads automatically
    - Built-in resilience with caching, retry, and recovery mechanisms
    - Intelligent batch processing for large documents
    - Job tracking system for monitoring progress
    
    Supports: PDF, DOCX, XLSX, PPTX, HTML, MD and more with:
    - Advanced layout analysis via Docling
    - Table structure preservation
    - Mathematical formula detection
    - Intelligent chunking and content classification
    - Azure OpenAI embeddings with batch optimization

    Args:
        files: Single file or list of files to upload
        document_service: Resilient document processing service with full features
        background_tasks: FastAPI background tasks for async processing

    Returns:
        Job ID for tracking processing progress (use /documents/upload/status/{job_id})
    """
    import logging
    import uuid

    # Generate unique job ID
    job_id = str(uuid.uuid4())

    # Handle both single file and list of files
    files_to_process = files

    logging.info(f"📄 Starting non-blocking upload job {job_id}: {len(files_to_process)} file(s)")

    # Validate all files first (this is quick)
    for file in files_to_process:
        if not file.filename:
            raise HTTPException(status_code=400, detail="All files must have filenames")

        file_ext = os.path.splitext(file.filename)[1].lower()
        if file_ext not in document_service.get_supported_formats():
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type '{file_ext}' in '{file.filename}'. Supported: {', '.join(document_service.get_supported_formats())}"
            )

    # Prepare file data for background processing (read files into memory)
    files_data = []
    for file in files_to_process:
        content = await file.read()
        files_data.append({
            "filename": file.filename,
            "content": content,
            "size": file.size or len(content)
        })
        # Reset file pointer for potential re-use
        await file.seek(0)

    # Start background processing
    background_tasks.add_task(_process_documents_background, job_id, files_data, document_service)

    # Start auto-cleanup task if not already started
    _start_auto_cleanup_task(background_tasks)

    logging.info(f"📄 Job {job_id} queued for background processing: {len(files_data)} files")

    # Return job ID immediately for tracking
    return JSONResponse(
        content={
            "message": f"Upload job started successfully for {len(files_data)} file(s)",
            "job_id": job_id,
            "status": "processing",
            "total_files": len(files_data),
            "tracking_url": f"/documents/upload/status/{job_id}",
            "processing_mode": "background",
            "note": "Use the job_id to track processing progress. The API remains responsive during processing."
        },
        status_code=202  # Accepted - processing in background
    )


@router.get("/documents/upload/status/{job_id}")
async def get_upload_job_status(job_id: str):
    """
    Get the current status of a background document processing job.
    
    Args:
        job_id: The unique job ID returned by /documents/upload
    
    Returns:
        Current job status, progress, and results
    """
    import logging

    logging.info(f"📊 Checking status for job {job_id}")

    if job_id not in processing_jobs:
        logging.warning(f"📊 Job {job_id} not found")
        raise HTTPException(
            status_code=404,
            detail=f"Job {job_id} not found. It may have expired or never existed."
        )

    job_info = processing_jobs[job_id]

    # Calculate progress percentage
    total_files = job_info.get("total_files", 1)
    processed_files = job_info.get("processed_files", 0)
    progress_percentage = int((processed_files / total_files) * 100) if total_files > 0 else 0

    # Build response based on status
    response_data = {
        "job_id": job_id,
        "status": job_info["status"],
        "progress": {
            "total_files": total_files,
            "processed_files": processed_files,
            "percentage": progress_percentage,
            "current_file": job_info.get("current_file", "")
        },
        "started_at": job_info.get("started_at"),
        "results": {
            "successful": len(job_info.get("results", [])),
            "failed": len(job_info.get("errors", []))
        }
    }

    # Add completion info if job is done
    if job_info["status"] in ["completed", "failed"]:
        response_data["completed_at"] = job_info.get("completed_at")

        if job_info["status"] == "completed":
            # Calculate total statistics
            results = job_info.get("results", [])
            total_chunks = sum(r.get("chunks_created", 0) for r in results)
            total_processing_time = sum(r.get("processing_time", 0) for r in results)

            response_data["completed_results"] = {
                "processed_files": results,
                "failed_files": job_info.get("errors", []),
                "summary": {
                    "total_successful": len(results),
                    "total_failed": len(job_info.get("errors", [])),
                    "total_chunks_created": total_chunks,
                    "total_processing_time": total_processing_time
                }
            }
        elif job_info["status"] == "failed":
            response_data["error"] = job_info.get("error", "Unknown error")
            response_data["error_type"] = job_info.get("error_type", "unknown")
        
        # Add warnings for completed jobs (duplicates, etc.)
        if job_info["status"] == "completed":
            if job_info.get("warning"):
                response_data["warning"] = job_info.get("warning")
                response_data["warning_type"] = job_info.get("warning_type", "info")

    logging.info(f"📊 Job {job_id} status: {job_info['status']} ({progress_percentage}% complete)")

    return JSONResponse(
        content=response_data,
        status_code=200
    )


@router.delete("/documents/upload/job/{job_id}")
async def cleanup_upload_job(job_id: str):
    """
    Clean up and remove a completed/failed job from memory.
    
    Useful for:
    - Cleaning up completed jobs to free memory
    - Removing old job data after results have been processed
    
    Args:
        job_id: The job ID to clean up
    
    Returns:
        Confirmation of cleanup
    """
    import logging

    logging.info(f"🧹 Cleaning up job {job_id}")

    if job_id not in processing_jobs:
        raise HTTPException(
            status_code=404,
            detail=f"Job {job_id} not found."
        )

    job_status = processing_jobs[job_id]["status"]

    if job_status == "processing":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot cleanup job {job_id} - it is still processing."
        )

    # Remove job from memory
    del processing_jobs[job_id]

    logging.info(f"✅ Job {job_id} cleaned up successfully")

    return JSONResponse(
        content={
            "message": f"Job {job_id} cleaned up successfully",
            "job_id": job_id,
            "previous_status": job_status
        },
        status_code=200
    )


@router.get("/documents/upload/jobs")
async def list_all_upload_jobs():
    """
    List all upload jobs (active, completed, and failed).
    
    Useful for:
    - Admin monitoring of background processing
    - Debugging job queue issues
    - System health monitoring
    
    Returns:
        List of all jobs with basic status information
    """
    import logging

    logging.info("📋 Listing all upload jobs")

    jobs_summary = []

    for job_id, job_info in processing_jobs.items():
        total_files = job_info.get("total_files", 1)
        processed_files = job_info.get("processed_files", 0)
        progress_percentage = int((processed_files / total_files) * 100) if total_files > 0 else 0

        jobs_summary.append({
            "job_id": job_id,
            "status": job_info["status"],
            "progress_percentage": progress_percentage,
            "total_files": total_files,
            "processed_files": processed_files,
            "successful_files": len(job_info.get("results", [])),
            "failed_files": len(job_info.get("errors", [])),
            "started_at": job_info.get("started_at"),
            "completed_at": job_info.get("completed_at"),
            "current_file": job_info.get("current_file", "")
        })

    # Sort by started_at (most recent first)
    jobs_summary.sort(key=lambda x: x.get("started_at", ""), reverse=True)

    # Count jobs by status
    status_counts = {}
    for job in jobs_summary:
        status = job["status"]
        status_counts[status] = status_counts.get(status, 0) + 1

    logging.info(f"📋 Found {len(jobs_summary)} upload jobs: {status_counts}")

    return JSONResponse(
        content={
            "jobs": jobs_summary,
            "summary": {
                "total_jobs": len(jobs_summary),
                "status_counts": status_counts
            }
        },
        status_code=200
    )


@router.get("/documents/search")
async def search_documents(
        query: str,
        document_service: DocumentQueryServiceDep,
        limit: int = 5,
        content_type: Optional[str] = Query(None,
                                            description="Filter by content type: text, table, formula, figure, header")
):
    """
    Enhanced document search with Docling's intelligent understanding.
    
    Features:
    - Semantic similarity search
    - Content type filtering (text, table, formula, etc.)
    - Hierarchical context from document structure
    - Page and section information

    Args:
        query: Search query
        limit: Maximum number of results to return
        content_type: Filter by content type (optional)
        document_service: Document processing service V2

    Returns:
        Enhanced search results with context and metadata
    """
    import logging
    logging.info(f"🔍 Enhanced search: '{query}' (limit: {limit}, type: {content_type})")

    try:
        results = document_service.search_documents(query, k=limit, filter_content_type=content_type)
        logging.info(f"🔍 Found {len(results)} enhanced matches for query: '{query}'")

        # Log top results for debugging
        for i, result in enumerate(results[:3], 1):
            score = result.get('score', 0)
            source = result.get('source', 'Unknown')
            content_type_found = result.get('content_type', 'text')
            context = result.get('context', '')
            logging.debug(f"🔍 Result {i}: {source} [{content_type_found}] (score: {score:.3f}) {context}")

        return {"results": results}
    except Exception as e:
        logging.error(f"❌ Error in enhanced search with query '{query}': {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Error searching documents: {str(e)}"
        )


@router.get("/documents/list")
async def list_documents(
        document_service: DocumentQueryServiceDep
):
    """
    List all documents in the vector store with enhanced Docling metadata.
    
    Returns enriched information including:
    - Content type distribution
    - Document structure features (tables, formulas)
    - Page ranges and processing statistics

    Returns:
        List of all documents with enhanced metadata
    """
    import logging
    logging.info("📁 Listing all documents with Docling enhancements")

    try:
        documents = document_service.list_documents()
        logging.info(f"📁 Found {len(documents)} documents in enhanced vector store")

        # Log document names for debugging
        for i, doc in enumerate(documents[:5], 1):  # Log first 5
            doc_name = doc.get('source', 'Unknown')
            chunks = doc.get('chunk_count', 'Unknown')
            content_types = doc.get('content_types', [])
            has_tables = doc.get('has_tables', False)
            has_formulas = doc.get('has_formulas', False)
            total_pages = doc.get('total_pages', 0)

            features = []
            if has_tables: features.append('tables')
            if has_formulas: features.append('formulas')
            features_str = f" [{', '.join(features)}]" if features else ""

            logging.debug(
                f"📁 Document {i}: {doc_name} ({chunks} chunks, {total_pages} pages, {len(content_types)} types){features_str}")

        return {"documents": documents}
    except Exception as e:
        logging.error(f"❌ Error listing enhanced documents: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Error listing documents: {str(e)}"
        )


@router.get("/documents/download/{document_name:path}")
async def download_document(
        document_name: str,
        document_service: DocumentQueryServiceDep
):
    """
    Download a document from Azure Blob Storage
    
    Args:
        document_name: Name of the document to download
        
    Returns:
        File response with the document
    """
    import logging
    logging.info(f"⬇️ Starting download for document: '{document_name}'")

    try:
        # Download the blob to a temporary file
        temp_file_path = document_service.download_blob_to_temp(document_name)

        # Get the filename for the response
        filename = os.path.basename(document_name)

        logging.info(f"✅ Successfully prepared download for document: '{filename}'")

        # Return the file as a response
        return FileResponse(
            path=temp_file_path,
            filename=filename,
            media_type='application/octet-stream'
        )

    except Exception as e:
        logging.error(f"❌ Error downloading document '{document_name}': {str(e)}")
        raise HTTPException(
            status_code=404,
            detail=f"Document not found or error downloading: {str(e)}"
        )


@router.get("/documents/statistics")
async def get_document_statistics(
        document_service: DocumentQueryServiceDep
):
    """
    Get comprehensive statistics about processed documents with Docling enhancements.
    
    Provides insights into:
    - Total documents and chunks processed
    - Content type distribution (text, tables, formulas, etc.)
    - Documents with special features
    - Processing efficiency metrics
    
    Returns:
        Detailed statistics about the document collection
    """
    import logging
    logging.info("📊 Generating comprehensive document statistics")

    try:
        stats = document_service.get_statistics()

        # Log key metrics
        logging.info(f"📊 Statistics: {stats['total_documents']} docs, {stats['total_chunks']} chunks")
        logging.info(f"📊 Content types: {list(stats['content_type_distribution'].keys())}")
        logging.info(
            f"📊 Special features: {stats['documents_with_tables']} with tables, {stats['documents_with_formulas']} with formulas")

        return {
            "statistics": stats,
            "summary": {
                "processing_engine": "Docling V2",
                "enhanced_features": [
                    "Advanced layout analysis",
                    "Table structure preservation",
                    "Mathematical formula detection",
                    "Intelligent content classification",
                    "Azure OpenAI embeddings integration"
                ]
            }
        }
    except Exception as e:
        logging.error(f"❌ Error generating statistics: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Error generating statistics: {str(e)}"
        )


@router.delete("/documents/{document_name}")
async def delete_document(
        document_name: str,
        document_service: DocumentQueryServiceDep
):
    """
    Delete a document and all its chunks from the vector store.
    
    Args:
        document_name: Name of the document to delete
        document_service: Document processing service V2
    
    Returns:
        Confirmation of deletion with count of removed chunks
    """
    import logging
    logging.info(f"🗑️ Deleting document: '{document_name}'")

    try:
        deleted_count = document_service.delete_document(document_name)

        if deleted_count > 0:
            logging.info(f"✅ Successfully deleted '{document_name}': {deleted_count} chunks removed")
            return {
                "message": f"Document '{document_name}' deleted successfully",
                "chunks_deleted": deleted_count
            }
        else:
            logging.warning(f"⚠️ Document '{document_name}' not found or already deleted")
            raise HTTPException(
                status_code=404,
                detail=f"Document '{document_name}' not found"
            )

    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"❌ Error deleting document '{document_name}': {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Error deleting document: {str(e)}"
        )


@router.post("/documents/sync-blobs")
async def sync_blobs_endpoint(
        blob_sync_service: BlobSyncService = Depends(get_blob_sync_service)
):
    """
    Synchronize documents from Azure Blob Storage with the vector store.
    """
    import logging
    logging.info("🔄 Starting Azure Blob Storage synchronization")

    try:
        result = blob_sync_service.sync_blobs()

        # Log sync results
        if isinstance(result, dict):
            new_docs = result.get('new_documents', 0)
            updated_docs = result.get('updated_documents', 0)
            total_docs = result.get('total_documents', 0)
            logging.info(f"✅ Sync completed: {new_docs} new, {updated_docs} updated, {total_docs} total documents")
        else:
            logging.info("✅ Azure Blob sync completed successfully")

        return JSONResponse(content=result, status_code=200)
    except Exception as e:
        logging.error(f"❌ Error during Azure Blob sync: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# ===== ADMIN DASHBOARD ENDPOINTS =====

# Redis cache helper functions for admin dashboard
async def get_cached_dashboard_stats(cache_key: str):
    """Get cached dashboard statistics from Redis"""
    try:
        import json
        import redis.asyncio as redis
        from app.core.config import settings
        
        # Connect to Redis
        redis_client = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            password=settings.REDIS_PASSWORD if settings.REDIS_PASSWORD else None,
            ssl=settings.REDIS_SSL,
            db=settings.REDIS_DB,
            decode_responses=True
        )
        
        cached_data = await redis_client.get(cache_key)
        await redis_client.close()
        
        if cached_data:
            return json.loads(cached_data)
        return None
    except Exception as e:
        import logging
        logging.warning(f"Redis cache read failed: {e}")
        return None

async def set_cached_dashboard_stats(cache_key: str, data: dict, ttl_seconds: int = 300):
    """Cache dashboard statistics in Redis with TTL"""
    try:
        import json
        import redis.asyncio as redis
        from app.core.config import settings
        
        # Connect to Redis
        redis_client = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            password=settings.REDIS_PASSWORD if settings.REDIS_PASSWORD else None,
            ssl=settings.REDIS_SSL,
            db=settings.REDIS_DB,
            decode_responses=True
        )
        
        await redis_client.setex(cache_key, ttl_seconds, json.dumps(data))
        await redis_client.close()
        
        import logging
        logging.info(f"📦 Cached dashboard stats with {ttl_seconds}s TTL")
    except Exception as e:
        import logging
        logging.warning(f"Redis cache write failed: {e}")

@router.get("/documents/admin/dashboard")
async def get_admin_dashboard(
        document_query_service: DocumentQueryServiceDep,
        document_service: ResilientDocumentService = Depends(get_resilient_document_service)
):
    """
    Get admin dashboard data.
    
    Combines multiple info:
    - System overview and processing statistics
    - Queue status and health metrics  
    - Cache information and usage
    - Document collection statistics
    
    Returns:
        Comprehensive admin dashboard data
    """
    import logging
    logging.info("📊 Loading admin dashboard data")

    # Check cache first
    cache_key = "admin_dashboard_stats"
    cached_result = await get_cached_dashboard_stats(cache_key)
    if cached_result:
        logging.info("📦 Returning cached admin dashboard data")
        return JSONResponse(content=cached_result, status_code=200)
    
    logging.info("📊 No cache found, generating fresh admin dashboard data")

    try:
        dashboard_data = {}

        # Get processing stats once and reuse
        processing_stats = {}
        try:
            processing_stats = document_service.get_processing_stats()
        except Exception as e:
            logging.warning(f"Failed to get processing stats: {e}")
            processing_stats = {"error": str(e)}

        # 1. Processing Statistics (from processing-stats endpoint)
        try:
            stats_with_features = processing_stats.copy()
            stats_with_features.update({
                "system_status": "operational",
                "resilience_enabled": True,
                "features": {
                    "caching": True,
                    "retry_queue": True,
                    "dead_letter_queue": True,
                    "batch_processing": True
                }
            })
            dashboard_data["processing_stats"] = stats_with_features
        except Exception as e:
            logging.warning(f"Failed to format processing stats: {e}")
            dashboard_data["processing_stats"] = {"error": str(e)}

        # 2. Queue Status (reuse processing stats)
        try:
            queue_count = processing_stats.get("queued_jobs", 0)
            dlq_count = processing_stats.get("dlq_jobs", 0)

            dashboard_data["queue_status"] = {
                "retry_queue_count": queue_count,
                "dead_letter_queue_count": dlq_count,
                "system_health": "healthy" if dlq_count == 0 else "attention_needed"
            }
        except Exception as e:
            logging.warning(f"Failed to get queue status: {e}")
            dashboard_data["queue_status"] = {"error": str(e)}

        # 3. Cache Overview (reuse processing stats + quick async cache size)
        try:
            cache_connected = processing_stats.get("cache_connected", False)
            cache_keys = processing_stats.get("cache_keys", 0)
            memory_usage = processing_stats.get("memory_usage", "N/A")

            # Get cache directory info if available (optimized async)
            cache_dir_info = {"path": str(document_service.cache_dir), "size_mb": 0, "file_count": 0}

            if hasattr(document_service, 'cache_dir'):
                try:
                    cache_dir_info = await get_cache_size_async(document_service.cache_dir)
                except Exception as e:
                    logging.debug(f"Cache size calculation skipped: {e}")
                    cache_dir_info = {"path": str(document_service.cache_dir), "size_mb": 0, "file_count": 0}

            dashboard_data["cache_overview"] = {
                "connected": cache_connected,
                "keys": cache_keys,
                "memory_usage": memory_usage,
                "local_cache": cache_dir_info
            }
        except Exception as e:
            logging.warning(f"Failed to get cache overview: {e}")
            dashboard_data["cache_overview"] = {"error": str(e)}

        # 4. Document Statistics (from statistics endpoint)
        try:
            doc_stats = document_query_service.get_statistics()
            dashboard_data["document_stats"] = {
                "total_documents": doc_stats.get("total_documents", 0),
                "total_chunks": doc_stats.get("total_chunks", 0),
                "documents_with_tables": doc_stats.get("documents_with_tables", 0),
                "documents_with_formulas": doc_stats.get("documents_with_formulas", 0),
                "content_type_distribution": doc_stats.get("content_type_distribution", {})
            }
        except Exception as e:
            logging.warning(f"Failed to get document stats: {e}")
            dashboard_data["document_stats"] = {"error": str(e)}

        # 5. System Health Summary
        health_score = 100
        health_issues = []

        if dashboard_data.get("queue_status", {}).get("retry_queue_count", 0) > 0:
            health_score -= 10
            health_issues.append(f"Retry queue has {dashboard_data['queue_status']['retry_queue_count']} pending jobs")

        if dashboard_data.get("queue_status", {}).get("dead_letter_queue_count", 0) > 0:
            health_score -= 30
            health_issues.append(
                f"Dead letter queue has {dashboard_data['queue_status']['dead_letter_queue_count']} failed jobs")

        if dashboard_data.get("cache_overview", {}).get("total_size_mb", 0) > 1000:  # > 1GB
            health_score -= 5
            health_issues.append("Cache size is large, consider cleanup")

        dashboard_data["system_health"] = {
            "score": max(0, health_score),
            "status": "healthy" if health_score >= 90 else "warning" if health_score >= 70 else "critical",
            "issues": health_issues
        }

        logging.info(f"✅ Admin dashboard loaded successfully (health: {health_score}%)")

        # Prepare response data
        response_data = {
            "dashboard": dashboard_data,
            "timestamp": str(__import__('datetime').datetime.now(__import__('datetime').timezone.utc)),
            "summary": f"System health: {health_score}%, {len(health_issues)} issues detected"
        }
        
        # Cache the result for 5 minutes (300 seconds)
        await set_cached_dashboard_stats(cache_key, response_data, ttl_seconds=300)

        return JSONResponse(
            content=response_data,
            status_code=200
        )

    except Exception as e:
        logging.error(f"❌ Failed to load admin dashboard: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Admin dashboard loading failed: {str(e)}"
        )


# ===== RESILIENCE ADMINISTRATION ENDPOINTS =====

@router.post("/documents/admin/retry-queue")
async def process_retry_queue(
        document_service: ResilientDocumentService = Depends(get_resilient_document_service)
):
    """
    Process all jobs in the retry queue.
    
    Useful for:
    - Recovering from batch processing failures
    - Manual intervention after system recovery
    - Clearing accumulated failed jobs
    """
    import logging
    logging.info("📋 Processing retry queue manually")

    try:
        stats = document_service.process_retry_queue()

        return JSONResponse(
            content={
                "message": "Retry queue processed successfully",
                "processing_stats": stats
            },
            status_code=200
        )
    except Exception as e:
        logging.error(f"❌ Retry queue processing failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Retry processing failed: {str(e)}"
        )


# REMOVED: get_processing_stats endpoint - data now available in /admin/dashboard


@router.get("/documents/admin/cache-info")
async def get_cache_info(
        document_service: ResilientDocumentService = Depends(get_resilient_document_service)
):
    """
    Get detailed information about the resilience cache system.
    
    Includes:
    - Cache directory structure and sizes
    - File counts per cache type
    - Disk usage statistics
    - Cache performance metrics
    """
    import logging
    from pathlib import Path

    logging.info("📦 Retrieving cache information")

    try:
        # Get basic processing stats
        stats = document_service.get_processing_stats()

        # Calculate cache directory sizes
        cache_dir = Path(document_service.cache_dir)
        total_size = 0
        cache_details = {}

        for cache_subdir_name, cache_subdir_path in [
            ("chunks", document_service.chunks_cache_dir),
            ("embeddings", document_service.embeddings_cache_dir),
            ("jobs", document_service.jobs_cache_dir),
            ("queue", document_service.queue_dir),
            ("dlq", document_service.dlq_dir)
        ]:
            subdir_size = 0
            file_count = 0

            if cache_subdir_path.exists():
                for file_path in cache_subdir_path.iterdir():
                    if file_path.is_file():
                        file_size = file_path.stat().st_size
                        subdir_size += file_size
                        file_count += 1

            cache_details[cache_subdir_name] = {
                "path": str(cache_subdir_path),
                "size_bytes": subdir_size,
                "size_mb": round(subdir_size / (1024 * 1024), 2),
                "file_count": file_count
            }
            total_size += subdir_size

        return JSONResponse(
            content={
                "cache_overview": {
                    "cache_directory": str(cache_dir),
                    "total_size_bytes": total_size,
                    "total_size_mb": round(total_size / (1024 * 1024), 2),
                    "enabled": True
                },
                "cache_details": cache_details,
                "processing_stats": stats
            },
            status_code=200
        )
    except Exception as e:
        logging.error(f"❌ Failed to get cache info: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Cache info retrieval failed: {str(e)}"
        )


@router.post("/documents/admin/cleanup-cache")
async def cleanup_old_cache(
        days: int = Query(7, description="Remove cache files older than this many days"),
        document_service: ResilientDocumentService = Depends(get_resilient_document_service)
):
    """
    Clean up old cache files to free disk space.
    
    Args:
        days: Remove cache files older than this many days (default: 7)
    
    Returns:
        Cleanup statistics and freed space information
    """
    import logging

    logging.info(f"🧹 Starting cache cleanup: removing files older than {days} days")

    try:
        cleaned_count = document_service.cleanup_old_cache(days)

        return JSONResponse(
            content={
                "message": "Cache cleanup completed successfully",
                "cleanup_stats": {
                    "files_removed": cleaned_count,
                    "cutoff_days": days
                }
            },
            status_code=200
        )
    except Exception as e:
        logging.error(f"❌ Cache cleanup failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Cache cleanup failed: {str(e)}"
        )


@router.get("/documents/admin/queue-status")
async def get_queue_status(
        document_service: ResilientDocumentService = Depends(get_resilient_document_service)
):
    """
    Get detailed status of processing queues and failed jobs.
    
    Provides:
    - Retry queue job details
    - Dead letter queue status
    - Sample job information for debugging
    - Queue health metrics
    """
    import logging
    import json

    logging.info("📋 Retrieving detailed queue status")

    try:
        # Get basic processing stats
        stats = document_service.get_processing_stats()

        # Get queue file details
        queue_files = list(document_service.queue_dir.glob("*.json"))
        dlq_files = list(document_service.dlq_dir.glob("*.json"))

        # Sample queue jobs (first 5)
        queue_jobs = []
        for queue_file in queue_files[:5]:
            try:
                with open(queue_file, 'r') as f:
                    job_data = json.load(f)
                    queue_jobs.append({
                        "job_id": job_data.get("job_id"),
                        "file_name": job_data.get("file_name"),
                        "retry_count": job_data.get("retry_count", 0),
                        "status": job_data.get("status"),
                        "created_at": job_data.get("created_at"),
                        "error_message": job_data.get("error_message")
                    })
            except Exception as file_error:
                logging.warning(f"Error reading queue file {queue_file}: {file_error}")

        # Sample DLQ jobs (first 5)
        dlq_jobs = []
        for dlq_file in dlq_files[:5]:
            try:
                with open(dlq_file, 'r') as f:
                    job_data = json.load(f)
                    dlq_jobs.append({
                        "job_id": job_data.get("job_id"),
                        "file_name": job_data.get("file_name"),
                        "retry_count": job_data.get("retry_count", 0),
                        "status": job_data.get("status"),
                        "created_at": job_data.get("created_at"),
                        "error_message": job_data.get("error_message")
                    })
            except Exception as file_error:
                logging.warning(f"Error reading DLQ file {dlq_file}: {file_error}")

        return JSONResponse(
            content={
                "queue_overview": {
                    "retry_queue_count": len(queue_files),
                    "dead_letter_queue_count": len(dlq_files),
                    "system_health": "healthy" if len(dlq_files) == 0 else "attention_needed"
                },
                "sample_jobs": {
                    "retry_queue": queue_jobs,
                    "dead_letter_queue": dlq_jobs
                },
                "processing_stats": stats
            },
            status_code=200
        )
    except Exception as e:
        logging.error(f"❌ Failed to get queue status: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Queue status retrieval failed: {str(e)}"
        )
