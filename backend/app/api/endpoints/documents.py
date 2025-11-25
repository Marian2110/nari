"""Document management API endpoints - refactored"""
import json
import logging
import os
import uuid
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, Query, BackgroundTasks, Request, Form
from fastapi.responses import JSONResponse, FileResponse

from app.api.endpoints.background.document_processor import (
    processing_jobs,
    process_documents_background,
    process_documents_background_with_translation
)
from app.api.endpoints.managers.cleanup_manager import start_auto_cleanup_task
from app.application.services.admin_dashboard_service import AdminDashboardService
from app.application.services.document_translation_service import DocumentTranslationService
from app.application.services.resilient_document_service import ResilientDocumentService
from app.core.dependencies import (
    get_resilient_document_service,
    get_translation_config,
    ResilientDocumentServiceDep,
    DocumentQueryServiceDep
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["documents"])


# ===== DOCUMENT UPLOAD ENDPOINTS =====

@router.post("/documents/upload")
async def upload_documents(
        request: Request,
        document_service: ResilientDocumentServiceDep,
        files: List[UploadFile] = File(...),
        background_tasks: BackgroundTasks = BackgroundTasks(),
        enable_translation: str = Form("false", description="Enable document translation")
):
    """
    Smart document upload endpoint with integrated resilience, automatic batch processing,
    and optional translation support.

    Args:
        files: Single file or list of files to upload
        enable_translation: Enable document translation (default: False)
        document_service: Resilient document processing service
        background_tasks: FastAPI background tasks for async processing

    Returns:
        Job ID for tracking processing progress (use /documents/upload/status/{job_id})
    """
    # Generate unique job ID
    job_id = str(uuid.uuid4())

    # DEBUG: Log all form data from request
    try:
        form_data = await request.form()
        logger.info(f"JOB {job_id}: RAW FORM DATA: {dict(form_data)}")
        for key, value in form_data.items():
            logger.info(f"JOB {job_id}: Form field '{key}' = '{value}' (type: {type(value)})")
    except Exception as e:
        logger.warning(f"JOB {job_id}: Could not read form data: {e}")

    # Handle both single file and list of files
    files_to_process = files

    # Convert string parameter to boolean
    enable_translation_bool = enable_translation.lower() in ('true', '1', 'yes', 'on')

    # DEBUG: Log translation parameter and its conversion
    logger.info(
        f"JOB {job_id}: enable_translation raw = '{enable_translation}' -> converted = {enable_translation_bool}")

    # Get enhanced service only when translation is requested
    actual_enhanced_service = None
    if enable_translation_bool:
        logger.info(f"JOB {job_id}: Translation is ENABLED - creating enhanced service")
        try:
            # Create translation service manually
            blob_storage_service = document_service.base_service
            translation_config = get_translation_config()

            translation_service = DocumentTranslationService(
                blob_storage_service=blob_storage_service,
                config=translation_config
            )

            # Create enhanced service
            from app.application.services.enhanced_document_processing_service import EnhancedDocumentProcessingService
            actual_enhanced_service = EnhancedDocumentProcessingService(
                base_document_service=document_service.base_service,
                translation_service=translation_service,
                language_detector=None
            )

            logger.info(f"JOB {job_id}: Enhanced service created successfully for translation")
        except Exception as e:
            logger.error(f"JOB {job_id}: Failed to create enhanced service: {e}")
            raise HTTPException(
                status_code=503,
                detail="Translation service temporarily unavailable. Please try again later or disable translation."
            )
    else:
        logger.info(f"JOB {job_id}: Translation is DISABLED - using regular service")

    # Determine which service to use based on translation requirement
    service_to_use = actual_enhanced_service if enable_translation_bool else document_service
    service_name = "enhanced (with translation)" if enable_translation_bool else "resilient"

    if not document_service:
        logger.warning(f"Document service not available for job {job_id}")
        raise HTTPException(
            status_code=503,
            detail="Document processing service temporarily unavailable. Please try again later."
        )

    logger.info(
        f"Starting non-blocking upload job {job_id}: {len(files_to_process)} file(s) using {service_name} service")

    # Validate all files first (this is quick)
    for file in files_to_process:
        if not file.filename:
            raise HTTPException(status_code=400, detail="All files must have filenames")

        file_ext = os.path.splitext(file.filename)[1].lower()
        supported_formats = service_to_use.get_supported_formats()
        if file_ext not in supported_formats:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type '{file_ext}' in '{file.filename}'. Supported: {', '.join(supported_formats)}")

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
    if enable_translation_bool and actual_enhanced_service:
        # Use enhanced service with translation
        logger.info(f"JOB {job_id}: Starting ENHANCED background task with translation")
        background_tasks.add_task(process_documents_background_with_translation,
                                  job_id, files_data, actual_enhanced_service, enable_translation_bool)
    else:
        # Use regular resilient service
        logger.info(f"JOB {job_id}: Starting REGULAR background task without translation")
        background_tasks.add_task(process_documents_background, job_id, files_data, document_service)

    # Start auto-cleanup task if not already started
    start_auto_cleanup_task(processing_jobs)

    logger.info(f"Job {job_id} queued for background processing: {len(files_data)} files")

    # Return job ID immediately for tracking
    translation_note = " with translation" if enable_translation_bool and actual_enhanced_service else ""
    return JSONResponse(
        content={
            "message": f"Upload job started successfully for {len(files_data)} file(s){translation_note}",
            "job_id": job_id,
            "status": "processing",
            "total_files": len(files_data),
            "tracking_url": f"/documents/upload/status/{job_id}",
            "processing_mode": "background",
            "translation_enabled": enable_translation_bool and actual_enhanced_service is not None,
            "service_type": service_name,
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
    logger.debug(f"Checking status for job {job_id}")

    if job_id not in processing_jobs:
        logger.warning(f"Job {job_id} not found")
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
        },
        "translation_enabled": job_info.get("translation_enabled", False)
    }

    # Add completion info if job is done
    if job_info["status"] in ["completed", "failed"]:
        response_data["completed_at"] = job_info.get("completed_at")

        if job_info["status"] == "completed":
            # Calculate total statistics
            results = job_info.get("results", [])
            total_chunks = sum(r.get("chunks_created", 0) for r in results)
            total_processing_time = sum(r.get("processing_time", 0) for r in results)

            # Calculate translation statistics
            translation_enabled = job_info.get("translation_enabled", False)
            translated_files = 0
            total_characters_translated = 0
            total_translation_time = 0

            if translation_enabled:
                for result in results:
                    translation_info = result.get("translation", {})
                    if translation_info.get("performed", False):
                        translated_files += 1
                        total_characters_translated += translation_info.get("characters_translated", 0)
                        total_translation_time += translation_info.get("translation_time", 0)

            summary_data = {
                "total_successful": len(results),
                "total_failed": len(job_info.get("errors", [])),
                "total_chunks_created": total_chunks,
                "total_processing_time": total_processing_time
            }

            # Add translation summary if enabled
            if translation_enabled:
                summary_data["translation_summary"] = {
                    "documents_translated": translated_files,
                    "total_characters_translated": total_characters_translated,
                    "total_translation_time": total_translation_time
                }

            response_data["completed_results"] = {
                "processed_files": results,
                "failed_files": job_info.get("errors", []),
                "summary": summary_data
            }
        elif job_info["status"] == "failed":
            response_data["error"] = job_info.get("error", "Unknown error")
            response_data["error_type"] = job_info.get("error_type", "unknown")

        # Add warnings for completed jobs (duplicates, etc.)
        if job_info["status"] == "completed":
            if job_info.get("warning"):
                response_data["warning"] = job_info.get("warning")
                response_data["warning_type"] = job_info.get("warning_type", "info")

    logger.info(f"Job {job_id} status: {job_info['status']} ({progress_percentage}% complete)")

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
    logger.info(f"Cleaning up job {job_id}")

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

    logger.info(f"Job {job_id} cleaned up successfully")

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
    logger.info("Listing all upload jobs")

    jobs_summary = []

    for job_id, job_info in processing_jobs.items():
        total_files = job_info.get("total_files", 1)
        processed_files = job_info.get("processed_files", 0)
        progress_percentage = int((processed_files / total_files) * 100) if total_files > 0 else 0

        job_summary = {
            "job_id": job_id,
            "status": job_info["status"],
            "progress_percentage": progress_percentage,
            "total_files": total_files,
            "processed_files": processed_files,
            "successful_files": len(job_info.get("results", [])),
            "failed_files": len(job_info.get("errors", [])),
            "started_at": job_info.get("started_at"),
            "completed_at": job_info.get("completed_at"),
            "current_file": job_info.get("current_file", ""),
            "translation_enabled": job_info.get("translation_enabled", False)
        }

        # Add translation statistics if enabled and completed
        if job_info.get("translation_enabled", False) and job_info["status"] == "completed":
            results = job_info.get("results", [])
            translated_count = sum(1 for r in results if r.get("translation", {}).get("performed", False))
            job_summary["translated_files"] = translated_count

        jobs_summary.append(job_summary)

    # Sort by started_at (most recent first)
    jobs_summary.sort(key=lambda x: x.get("started_at", ""), reverse=True)

    # Count jobs by status
    status_counts = {}
    for job in jobs_summary:
        status = job["status"]
        status_counts[status] = status_counts.get(status, 0) + 1

    logger.info(f"Found {len(jobs_summary)} upload jobs: {status_counts}")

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


# ===== DOCUMENT SEARCH AND QUERY ENDPOINTS =====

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
    logger.info(f"Enhanced search: '{query}' (limit: {limit}, type: {content_type})")

    try:
        results = document_service.search_documents(query, k=limit, filter_content_type=content_type)
        logger.info(f"Found {len(results)} enhanced matches for query: '{query}'")

        # Log top results for debugging
        for i, result in enumerate(results[:3], 1):
            score = result.get('score', 0)
            source = result.get('source', 'Unknown')
            content_type_found = result.get('content_type', 'text')
            context = result.get('context', '')
            logger.debug(f"Result {i}: {source} [{content_type_found}] (score: {score:.3f}) {context}")

        return {"results": results}
    except Exception as e:
        logger.error(f"Error in enhanced search with query '{query}': {str(e)}")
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
    logger.debug("Listing all documents with Docling enhancements")

    try:
        documents = document_service.list_documents()
        logger.info(f"Found {len(documents)} documents in enhanced vector store")

        # Log document names for debugging
        for i, doc in enumerate(documents[:5], 1):  # Log first 5
            doc_name = doc.get('source', 'Unknown')
            chunks = doc.get('chunk_count', 'Unknown')
            content_types = doc.get('content_types', [])
            has_tables = doc.get('has_tables', False)
            has_formulas = doc.get('has_formulas', False)
            total_pages = doc.get('total_pages', 0)

            features = []
            if has_tables:
                features.append('tables')
            if has_formulas:
                features.append('formulas')
            features_str = f" [{', '.join(features)}]" if features else ""

            logger.debug(
                f"Document {i}: {doc_name} ({chunks} chunks, {total_pages} pages, {len(content_types)} types){features_str}")

        return {"documents": documents}
    except Exception as e:
        logger.error(f"Error listing enhanced documents: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Error listing documents: {str(e)}"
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
    logger.info("Generating comprehensive document statistics")

    try:
        stats = document_service.get_statistics()

        # Log key metrics
        logger.info(f"Statistics: {stats['total_documents']} docs, {stats['total_chunks']} chunks")
        logger.info(f"Content types: {list(stats['content_type_distribution'].keys())}")
        logger.info(
            f"Special features: {stats['documents_with_tables']} with tables, {stats['documents_with_formulas']} with formulas")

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
        logger.error(f"Error generating statistics: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Error generating statistics: {str(e)}"
        )


# ===== DOCUMENT DOWNLOAD ENDPOINTS =====

@router.get("/documents/download/{document_name:path}")
async def download_document(
        document_name: str,
        document_service: DocumentQueryServiceDep,
        version: str = Query("original", description="Version to download: 'original' or 'translated'")
):
    """
    Download a document from Azure Blob Storage with version support

    Args:
        document_name: Name of the document to download (e.g., 'Private Sector Roles.pdf')
        version: Which version to download - 'original' or 'translated'

    Returns:
        File response with the document
    """
    logger.info(f"Starting download for document: '{document_name}' (version: {version})")

    try:
        # Construct blob path based on requested version
        if version == "translated":
            blob_path = f"translated/{document_name}"
        else:  # version == "original"
            blob_path = f"originals/{document_name}"

        # Download the document
        logger.info(f"Downloading from blob path: '{blob_path}'")
        temp_file_path = document_service.download_blob_to_temp(blob_path)

        # Set filename for response
        filename = f"translated_{document_name}" if version == "translated" else document_name

        logger.info(f"Successfully prepared download for document: '{filename}' from '{blob_path}'")

        # Return the file as a response
        return FileResponse(
            path=temp_file_path,
            filename=filename,
            media_type='application/octet-stream'
        )

    except Exception as e:
        logger.error(f"Error downloading document '{document_name}': {str(e)}")
        raise HTTPException(
            status_code=404,
            detail=f"Document not found or error downloading: {str(e)}"
        )


@router.get("/documents/{document_name:path}/versions")
async def get_document_versions(
        document_name: str,
        document_service: DocumentQueryServiceDep
):
    """
    Check which versions of a document are available (original/translated)

    Args:
        document_name: Name of the document to check

    Returns:
        Available versions and their metadata
    """
    logger.info(f"Checking available versions for document: '{document_name}'")

    versions = {}

    # Check for original version
    try:
        original_path = f"originals/{document_name}"
        # Try to get blob info without downloading
        blob_manager = document_service.get_blob_storage_manager()
        if hasattr(blob_manager, 'blob_service_client'):
            blob_client = blob_manager.blob_service_client.get_blob_client(
                container=blob_manager.container_name, blob=original_path
            )
            if blob_client.exists():
                props = blob_client.get_blob_properties()
                versions['original'] = {
                    'available': True,
                    'size': props.size,
                    'last_modified': props.last_modified.isoformat(),
                    'download_url': f"/api/v1/documents/download/{document_name}?version=original"
                }
    except Exception as e:
        logger.debug(f"Original version not available: {e}")
        versions['original'] = {'available': False}

    # Check for translated version
    try:
        translated_path = f"translated/{document_name}"
        if hasattr(blob_manager, 'blob_service_client'):
            blob_client = blob_manager.blob_service_client.get_blob_client(
                container=blob_manager.container_name, blob=translated_path
            )
            if blob_client.exists():
                props = blob_client.get_blob_properties()
                versions['translated'] = {
                    'available': True,
                    'size': props.size,
                    'last_modified': props.last_modified.isoformat(),
                    'download_url': f"/api/v1/documents/download/{document_name}?version=translated"
                }
    except Exception as e:
        logger.debug(f"Translated version not available: {e}")
        versions['translated'] = {'available': False}

    return {
        'document_name': document_name,
        'versions': versions
    }


# ===== DOCUMENT DELETION ENDPOINTS =====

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
    logger.info(f"Deleting document: '{document_name}'")

    try:
        deleted_count = document_service.delete_document(document_name)

        if deleted_count > 0:
            logger.info(f"Successfully deleted '{document_name}': {deleted_count} chunks removed")
            return {
                "message": f"Document '{document_name}' deleted successfully",
                "chunks_deleted": deleted_count
            }
        else:
            logger.warning(f"Document '{document_name}' not found or already deleted")
            raise HTTPException(
                status_code=404,
                detail=f"Document '{document_name}' not found"
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting document '{document_name}': {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Error deleting document: {str(e)}"
        )


# ===== ADMIN DASHBOARD ENDPOINTS =====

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
    logger.debug("Loading admin dashboard data")

    try:
        # Create dashboard service
        dashboard_service = AdminDashboardService(
            document_query_service=document_query_service,
            resilient_document_service=document_service
        )

        # Get dashboard data with caching
        response_data = await dashboard_service.get_dashboard_with_cache()

        return JSONResponse(
            content=response_data,
            status_code=200
        )

    except Exception as e:
        logger.error(f"Failed to load admin dashboard: {e}")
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
    logger.info("Processing retry queue manually")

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
        logger.error(f"Retry queue processing failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Retry processing failed: {str(e)}"
        )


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
    logger.info("Retrieving cache information")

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
        logger.error(f"Failed to get cache info: {e}")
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
    logger.info(f"Starting cache cleanup: removing files older than {days} days")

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
        logger.error(f"Cache cleanup failed: {e}")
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
    logger.info("Retrieving detailed queue status")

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
                logger.warning(f"Error reading queue file {queue_file}: {file_error}")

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
                logger.warning(f"Error reading DLQ file {dlq_file}: {file_error}")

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
        logger.error(f"Failed to get queue status: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Queue status retrieval failed: {str(e)}"
        )
