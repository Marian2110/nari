import os
import shutil
from typing import List, Optional, Union

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, Query, BackgroundTasks
from fastapi.responses import JSONResponse, FileResponse

from app.core.dependencies import get_blob_sync_service, get_resilient_document_service, get_document_query_service, ResilientDocumentServiceDep, DocumentQueryServiceDep
from app.infrastructure.storage.blob_sync_service import BlobSyncService
from app.application.services.resilient_document_service import ResilientDocumentService

router = APIRouter(tags=["documents"])


# ===== HELPER FUNCTIONS =====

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
        stats = document_service.process_document_resilient(file_path)
        
        # PHASE 2: Upload to blob storage (CRITICAL - do this BEFORE cleanup)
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
        return {"success": False, "filename": file.filename, "error": str(e)}
    finally:
        if file_path:
            _cleanup_temp_file(file_path)


@router.post("/documents/upload")
async def upload_documents(
        document_service: ResilientDocumentServiceDep,
        files: List[UploadFile] = File(...),
        background_tasks: BackgroundTasks = BackgroundTasks()
):
    """
    Smart document upload endpoint with integrated resilience and automatic batch processing.
    
    Features:
    - Handles both single file and multiple file uploads automatically
    - Built-in resilience with caching, retry, and recovery mechanisms
    - Intelligent batch processing for large documents
    - Comprehensive error handling and detailed statistics
    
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
        Detailed processing results and statistics
    """
    import logging
    
    # Handle both single file and list of files
    files_to_process = files
    is_single_file = len(files) == 1
    
    logging.info(f"📄 Starting intelligent upload: {len(files_to_process)} file(s)")
    
    # Validate all files first
    for file in files_to_process:
        if not file.filename:
            raise HTTPException(status_code=400, detail="All files must have filenames")
        
        file_ext = os.path.splitext(file.filename)[1].lower()
        if file_ext not in document_service.get_supported_formats():
            raise HTTPException(
                status_code=400, 
                detail=f"Unsupported file type '{file_ext}' in '{file.filename}'. Supported: {', '.join(document_service.get_supported_formats())}"
            )
    
    # Process files with resilient service
    processed_files = []
    errors = []
    total_stats = {
        "total_chunks": 0,
        "total_processing_time": 0,
        "files_with_tables": 0,
        "files_with_formulas": 0,
        "content_types": set(),
        "cache_hits": 0,
        "processing_mode": "resilient_batch"
    }

    for i, file in enumerate(files_to_process, 1):
        logging.info(f"📄 Processing {i}/{len(files_to_process)}: '{file.filename}' (size: {file.size} bytes)")
        
        result = _process_single_document(file, document_service)

        if result["success"]:
            file_stats = {
                "filename": result["file_name"],
                "chunks_created": result["chunks_created"],
                "processing_time": result["processing_time_seconds"],
                "content_types": result["content_types"],
                "has_tables": result.get("has_tables", False),
                "has_formulas": result.get("has_formulas", False),
                "total_pages": result.get("total_pages", 0),
                "cache_used": result.get("cache_used", False)
            }
            processed_files.append(file_stats)
            
            # Accumulate total stats
            total_stats["total_chunks"] += result["chunks_created"]
            total_stats["total_processing_time"] += result["processing_time_seconds"]
            if result.get("has_tables"):
                total_stats["files_with_tables"] += 1
            if result.get("has_formulas"):
                total_stats["files_with_formulas"] += 1
            if result.get("cache_used"):
                total_stats["cache_hits"] += 1
            total_stats["content_types"].update(result["content_types"])
            
            logging.info(f"✅ File {i}/{len(files_to_process)} processed: '{result['file_name']}' → {result['chunks_created']} chunks")
        else:
            errors.append({"filename": result["filename"], "error": result["error"]})
            logging.error(f"❌ File {i}/{len(files_to_process)} failed: '{result['filename']}' - {result['error']}")

    # Convert set to list for JSON serialization
    total_stats["content_types"] = list(total_stats["content_types"])
    
    # Build response based on upload type
    if is_single_file and len(processed_files) == 1:
        # Single file response format
        file_result = processed_files[0]
        logging.info(f"✅ Single file upload completed: '{file_result['filename']}' → {file_result['chunks_created']} chunks")
        
        return JSONResponse(
            content={
                "message": f"Document '{file_result['filename']}' processed successfully with resilience",
                "processing_stats": {
                    "chunks_created": file_result["chunks_created"],
                    "processing_time": file_result["processing_time"],
                    "content_types": file_result["content_types"],
                    "has_tables": file_result["has_tables"],
                    "has_formulas": file_result["has_formulas"],
                    "total_pages": file_result["total_pages"],
                    "cache_used": file_result["cache_used"],
                    "processing_engine": "Resilient Docling V2"
                }
            },
            status_code=200
        )
    elif is_single_file and len(errors) == 1:
        # Single file error
        error = errors[0]
        logging.error(f"❌ Single file upload failed: '{error['filename']}' - {error['error']}")
        raise HTTPException(
            status_code=500,
            detail=f"Error processing document '{error['filename']}': {error['error']}"
        )
    else:
        # Batch response format
        logging.info(f"📁 Batch upload completed: {len(processed_files)} successful, {len(errors)} failed")
        
        return JSONResponse(
            content={
                "message": f"Batch processing completed: {len(processed_files)} successful, {len(errors)} failed",
                "processed": processed_files,
                "failed": errors,
                "summary": {
                    "total_processed": len(processed_files),
                    "total_failed": len(errors),
                    "total_files": len(files_to_process)
                },
                "batch_statistics": total_stats,
                "resilience_features": {
                    "cache_hits": total_stats["cache_hits"],
                    "retry_enabled": True,
                    "queue_management": True,
                    "processing_engine": "Resilient Docling V2"
                }
            },
            status_code=200
        )


@router.get("/documents/search")
async def search_documents(
        query: str,
        document_service: DocumentQueryServiceDep,
        limit: int = 5,
        content_type: Optional[str] = Query(None, description="Filter by content type: text, table, formula, figure, header")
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
            
            logging.debug(f"📁 Document {i}: {doc_name} ({chunks} chunks, {total_pages} pages, {len(content_types)} types){features_str}")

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
        logging.info(f"📊 Special features: {stats['documents_with_tables']} with tables, {stats['documents_with_formulas']} with formulas")
        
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

@router.get("/documents/admin/dashboard")
async def get_admin_dashboard(
        document_query_service: DocumentQueryServiceDep,
        document_service: ResilientDocumentService = Depends(get_resilient_document_service)
):
    """
    Get consolidated admin dashboard data.
    
    Combines multiple admin endpoints into a single response for efficient dashboard loading:
    - System overview and processing statistics
    - Queue status and health metrics  
    - Cache information and usage
    - Document collection statistics
    
    Returns:
        Comprehensive admin dashboard data
    """
    import logging
    logging.info("📊 Loading admin dashboard data")
    
    try:
        dashboard_data = {}
        
        # 1. Processing Statistics (from processing-stats endpoint)
        try:
            processing_stats = document_service.get_processing_stats()
            processing_stats.update({
                "system_status": "operational",
                "resilience_enabled": True,
                "features": {
                    "caching": True,
                    "retry_queue": True,
                    "dead_letter_queue": True,
                    "batch_processing": True
                }
            })
            dashboard_data["processing_stats"] = processing_stats
        except Exception as e:
            logging.warning(f"Failed to get processing stats: {e}")
            dashboard_data["processing_stats"] = {"error": str(e)}
        
        # 2. Queue Status (from SOLID architecture stats)
        try:
            stats = document_service.get_processing_stats()
            queue_count = stats.get("queued_jobs", 0)
            dlq_count = stats.get("dlq_jobs", 0)
            
            dashboard_data["queue_status"] = {
                "retry_queue_count": queue_count,
                "dead_letter_queue_count": dlq_count,
                "system_health": "healthy" if dlq_count == 0 else "attention_needed"
            }
        except Exception as e:
            logging.warning(f"Failed to get queue status: {e}")
            dashboard_data["queue_status"] = {"error": str(e)}
        
        # 3. Cache Overview (simplified for SOLID architecture)
        try:
            # Get cache statistics from processing stats
            processing_stats = document_service.get_processing_stats()
            cache_connected = processing_stats.get("cache_connected", False)
            cache_keys = processing_stats.get("cache_keys", 0)
            memory_usage = processing_stats.get("memory_usage", "N/A")
            
            # Get cache directory info if available
            cache_dir_info = {"path": str(document_service.cache_dir), "size_mb": 0, "file_count": 0}
            
            if hasattr(document_service, 'cache_dir'):
                from pathlib import Path
                cache_dir = Path(document_service.cache_dir)
                if cache_dir.exists():
                    total_size = sum(f.stat().st_size for f in cache_dir.rglob('*') if f.is_file())
                    file_count = sum(1 for f in cache_dir.rglob('*') if f.is_file())
                    cache_dir_info.update({
                        "size_mb": round(total_size / (1024 * 1024), 2),
                        "file_count": file_count
                    })
            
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
            health_issues.append(f"Dead letter queue has {dashboard_data['queue_status']['dead_letter_queue_count']} failed jobs")
        
        if dashboard_data.get("cache_overview", {}).get("total_size_mb", 0) > 1000:  # > 1GB
            health_score -= 5
            health_issues.append("Cache size is large, consider cleanup")
        
        dashboard_data["system_health"] = {
            "score": max(0, health_score),
            "status": "healthy" if health_score >= 90 else "warning" if health_score >= 70 else "critical",
            "issues": health_issues
        }
        
        logging.info(f"✅ Admin dashboard loaded successfully (health: {health_score}%)")
        
        return JSONResponse(
            content={
                "dashboard": dashboard_data,
                "timestamp": str(__import__('datetime').datetime.now(__import__('datetime').timezone.utc)),
                "summary": f"System health: {health_score}%, {len(health_issues)} issues detected"
            },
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
    from pathlib import Path
    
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
