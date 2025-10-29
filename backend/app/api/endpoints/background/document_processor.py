"""Background task processing for document uploads"""
import logging
from datetime import datetime, timezone

from fastapi import UploadFile

from app.api.endpoints.utils.document_helpers import (
    create_temp_directory,
    save_uploaded_file,
    cleanup_temp_file,
    MockUploadFile
)
from app.application.services.resilient_document_service import ResilientDocumentService

logger = logging.getLogger(__name__)

# Global job storage for tracking processing status
processing_jobs = {}


def _handle_value_error(ve: ValueError, filename: str) -> dict:
    """Common error handling for ValueError during document processing"""
    error_msg = str(ve)
    if "already exists" in error_msg:
        logger.warning(f"Duplicate document detected: '{filename}' - {error_msg}")
        return {"success": False, "filename": filename, "error": error_msg, "error_type": "duplicate"}
    else:
        logger.error(f"Document validation error for '{filename}': {error_msg}")
        return {"success": False, "filename": filename, "error": error_msg, "error_type": "validation"}


async def process_single_document_with_translation(
        file: UploadFile,
        enhanced_service
) -> dict:
    """Process a single document with enhanced service (includes translation if enabled)"""
    temp_dir = create_temp_directory()
    file_path = None

    try:
        file_path = save_uploaded_file(file, temp_dir)

        # PHASE 1: Enhanced processing with translation
        try:
            stats = await enhanced_service.process_document_with_translation(file_path)
        except ValueError as ve:
            return _handle_value_error(ve, file.filename)

        # Check if processing failed
        if isinstance(stats, dict) and not stats.get("success", True):
            error_msg = stats.get("error", "Processing failed")
            logger.error(f"Document processing failed: '{file.filename}' - {error_msg}")
            return {"success": False, "filename": file.filename, "error": error_msg, "error_type": "processing"}

        # PHASE 2: Upload original and translated documents to blob storage
        stats["uploaded_to_blob"] = False
        stats.setdefault("blob_uploads", {})

        if hasattr(enhanced_service.base_service, 'upload_blob'):
            # Upload original
            original_blob_name = f"originals/{file.filename}"
            logger.info(f"Uploading original '{file.filename}' to Azure Blob Storage at '{original_blob_name}'")
            original_upload_success = enhanced_service.base_service.upload_blob(file_path, original_blob_name)
            stats["blob_uploads"]["original"] = {
                "success": bool(original_upload_success),
                "blob_name": original_blob_name
            }

            # Upload translated if available
            translated_file_path = stats.get("file_paths", {}).get("translated_file_path")
            if translated_file_path and translated_file_path != file_path:
                translated_blob_name = f"translated/{file.filename}"
                logger.info(
                    f"Uploading translated '{file.filename}' to Azure Blob Storage at '{translated_blob_name}'")
                translated_upload_success = enhanced_service.base_service.upload_blob(translated_file_path,
                                                                                      translated_blob_name)
                stats["blob_uploads"]["translated"] = {
                    "success": bool(translated_upload_success),
                    "blob_name": translated_blob_name
                }

            # Mark overall upload flag
            stats["uploaded_to_blob"] = any(v.get("success") for v in stats["blob_uploads"].values())
        else:
            logger.warning("Base service has no upload_blob capability; skipping blob uploads")

        # PHASE 3: Cleanup temp files including translated document
        translated_file_path = stats.get("file_paths", {}).get("translated_file_path")
        if translated_file_path and translated_file_path != file_path:
            logger.debug(f"Cleaning up temporary translated file: {translated_file_path}")
            cleanup_temp_file(translated_file_path)

        stats["success"] = True
        return stats

    except Exception as e:
        error_msg = str(e)
        logger.error(f"Unexpected error processing '{file.filename}': {error_msg}")
        return {"success": False, "filename": file.filename, "error": error_msg, "error_type": "system"}
    finally:
        if file_path:
            cleanup_temp_file(file_path)
        # Also cleanup translated file if it exists
        if 'stats' in locals() and 'file_paths' in stats:
            translated_file_path = stats.get("file_paths", {}).get("translated_file_path")
            if translated_file_path and translated_file_path != file_path:
                cleanup_temp_file(translated_file_path)


def process_single_document(file: UploadFile, document_service: ResilientDocumentService) -> dict:
    """Process a single document with resilient service and return detailed stats"""
    temp_dir = create_temp_directory()
    file_path = None

    try:
        file_path = save_uploaded_file(file, temp_dir)

        # PHASE 1: Process document with resilient service
        try:
            stats = document_service.process_document_resilient(file_path)
        except ValueError as ve:
            return _handle_value_error(ve, file.filename)

        # Check if resilient processor returned a failed status (e.g., for duplicates)
        if isinstance(stats, dict) and stats.get("status") == "permanently_failed":
            error_msg = stats.get("error", "Processing failed")
            if "already exists" in error_msg.lower():
                logger.warning(f"Duplicate document detected via resilient processor: '{file.filename}' - {error_msg}")
                return {"success": False, "filename": file.filename, "error": error_msg, "error_type": "duplicate"}
            else:
                logger.error(f"Document processing failed permanently: '{file.filename}' - {error_msg}")
                return {"success": False, "filename": file.filename, "error": error_msg, "error_type": "system"}

        # PHASE 2: Upload to blob storage (ONLY if document processing was successful)
        logger.info(f"Uploading '{file.filename}' to /originals folder in Azure Blob Storage")
        original_blob_path = f"originals/{file.filename}"
        upload_success = document_service.upload_blob(file_path, original_blob_path)

        if upload_success:
            logger.info(f"Successfully uploaded '{file.filename}' to blob storage")
            stats["uploaded_to_blob"] = True
        else:
            logger.warning(f"Failed to upload '{file.filename}' to blob storage - download will not work")
            stats["uploaded_to_blob"] = False

        stats["success"] = True
        return stats

    except Exception as e:
        error_msg = str(e)
        logger.error(f"Unexpected error processing '{file.filename}': {error_msg}")
        return {"success": False, "filename": file.filename, "error": error_msg, "error_type": "system"}
    finally:
        if file_path:
            cleanup_temp_file(file_path)


async def process_documents_background_with_translation(job_id: str, files_data: list, enhanced_service,
                                                        enable_translation: bool = False):
    """Background task to process documents with optional translation support"""

    processing_jobs[job_id] = {
        "status": "processing",
        "total_files": len(files_data),
        "processed_files": 0,
        "results": [],
        "errors": [],
        "started_at": datetime.now(timezone.utc).isoformat(),
        "translation_enabled": enable_translation
    }

    try:
        for i, file_info in enumerate(files_data, 1):
            # Update progress
            processing_jobs[job_id]["current_file"] = file_info["filename"]
            processing_jobs[job_id]["processed_files"] = i - 1

            logger.info(f"Background processing with translation {i}/{len(files_data)}: '{file_info['filename']}'")

            mock_file = MockUploadFile(file_info["filename"], file_info["content"], file_info["size"])

            # Process with enhanced service (includes translation if enabled)
            result = await process_single_document_with_translation(mock_file, enhanced_service)

            if result["success"]:
                # Extract translation info if available
                translation_info = result.get("translation", {})

                file_stats = {
                    "filename": result.get("file_name", file_info["filename"]),
                    "chunks_created": result.get("chunks_created", 0),
                    "processing_time": result.get("total_processing_time_seconds", result.get("processing_time_seconds",
                                                                                              result.get(
                                                                                                  "processing_time",
                                                                                                  0))),
                    "content_types": result.get("content_types", []),
                    "has_tables": result.get("has_tables", False),
                    "has_formulas": result.get("has_formulas", False),
                    "total_pages": result.get("total_pages", 0),
                    "cache_used": result.get("cache_used", False)
                }

                # Add translation info if available
                if translation_info:
                    file_stats["translation"] = {
                        "performed": translation_info.get("translation_performed", False),
                        "status": translation_info.get("translation_status"),
                        "source_language": translation_info.get("source_language"),
                        "target_language": translation_info.get("target_language"),
                        "characters_translated": translation_info.get("characters_translated", 0),
                        "translation_time": translation_info.get("translation_time_seconds", 0)
                    }

                # Add blob upload information
                if "blob_uploads" in result:
                    file_stats["blob_uploads"] = result["blob_uploads"]

                processing_jobs[job_id]["results"].append(file_stats)

                # Enhanced logging with translation info
                if translation_info.get("translation_performed"):
                    logger.info(
                        f"Background file {i}/{len(files_data)} processed with translation: '{result.get('file_name', file_info['filename'])}' ({translation_info.get('source_language')} → {translation_info.get('target_language')}) → {result.get('chunks_created', 0)} chunks")
                else:
                    logger.info(
                        f"Background file {i}/{len(files_data)} processed: '{result.get('file_name', file_info['filename'])}' → {result.get('chunks_created', 0)} chunks")
            else:
                error_info = {"filename": result["filename"], "error": result["error"]}
                if result.get("error_type") == "duplicate":
                    error_info["error_type"] = "duplicate"
                processing_jobs[job_id]["errors"].append(error_info)

                if result.get("error_type") == "duplicate":
                    logger.warning(
                        f"Background file {i}/{len(files_data)} skipped (duplicate): '{result['filename']}' - {result['error']}")
                else:
                    logger.error(
                        f"Background file {i}/{len(files_data)} failed: '{result['filename']}' - {result['error']}")

        # Analyze results and set final status
        successful_count = len(processing_jobs[job_id]["results"])
        duplicate_errors = [e for e in processing_jobs[job_id]["errors"] if e.get("error_type") == "duplicate"]
        critical_errors = [e for e in processing_jobs[job_id]["errors"] if e.get("error_type") != "duplicate"]

        if critical_errors:
            processing_jobs[job_id]["status"] = "failed"
            error_details = critical_errors[0]
            processing_jobs[job_id]["error"] = error_details.get("error", "Processing failed")
            processing_jobs[job_id]["error_type"] = "critical"
            logger.error(
                f"Job {job_id} failed due to critical errors: {len(critical_errors)} critical, {len(duplicate_errors)} duplicates, {successful_count} successful")
        elif duplicate_errors and successful_count == 0:
            processing_jobs[job_id]["status"] = "failed"
            error_details = duplicate_errors[0]
            processing_jobs[job_id]["error"] = error_details.get("error", "Document already exists")
            processing_jobs[job_id]["error_type"] = "duplicate"
            logger.error(
                f"Job {job_id} failed - all documents were duplicates: {len(duplicate_errors)} duplicates, 0 new documents processed")
        elif duplicate_errors and successful_count > 0:
            processing_jobs[job_id]["status"] = "failed"
            error_details = duplicate_errors[0]
            processing_jobs[job_id][
                "error"] = f"Partial failure: {len(duplicate_errors)} document(s) were duplicates, {successful_count} processed successfully"
            processing_jobs[job_id]["error_type"] = "partial_duplicate"
            logger.error(
                f"Job {job_id} failed due to partial duplicates: {successful_count} successful, {len(duplicate_errors)} duplicates")
        else:
            processing_jobs[job_id]["status"] = "completed"
            logger.info(f"Job {job_id} completed successfully: {successful_count} files processed")

        processing_jobs[job_id]["processed_files"] = len(files_data)
        processing_jobs[job_id]["completed_at"] = datetime.now(timezone.utc).isoformat()

        translation_summary = ""
        if enable_translation:
            translated_count = sum(
                1 for r in processing_jobs[job_id]["results"] if r.get("translation", {}).get("performed"))
            translation_summary = f", {translated_count} translated"

        logger.info(
            f"Background processing completed for job {job_id}: {len(processing_jobs[job_id]['results'])} successful, {len(processing_jobs[job_id]['errors'])} failed{translation_summary}")

    except Exception as e:
        processing_jobs[job_id]["status"] = "failed"
        processing_jobs[job_id]["error"] = str(e)
        processing_jobs[job_id]["completed_at"] = datetime.now(timezone.utc).isoformat()
        logger.error(f"Background processing failed for job {job_id}: {e}")


def process_documents_background(job_id: str, files_data: list, document_service: ResilientDocumentService):
    """Background task to process documents without blocking the main thread"""

    processing_jobs[job_id] = {
        "status": "processing",
        "total_files": len(files_data),
        "processed_files": 0,
        "results": [],
        "errors": [],
        "started_at": datetime.now(timezone.utc).isoformat()
    }

    try:
        for i, file_info in enumerate(files_data, 1):
            # Update progress
            processing_jobs[job_id]["current_file"] = file_info["filename"]
            processing_jobs[job_id]["processed_files"] = i - 1

            logger.info(f"Background processing {i}/{len(files_data)}: '{file_info['filename']}'")

            mock_file = MockUploadFile(file_info["filename"], file_info["content"], file_info["size"])
            result = process_single_document(mock_file, document_service)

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
                logger.info(
                    f"Background file {i}/{len(files_data)} processed: '{result.get('file_name', file_info['filename'])}' → {result.get('chunks_created', 0)} chunks")
            else:
                error_info = {"filename": result["filename"], "error": result["error"]}
                if result.get("error_type") == "duplicate":
                    error_info["error_type"] = "duplicate"
                processing_jobs[job_id]["errors"].append(error_info)

                if result.get("error_type") == "duplicate":
                    logger.warning(
                        f"Background file {i}/{len(files_data)} skipped (duplicate): '{result['filename']}' - {result['error']}")
                else:
                    logger.error(
                        f"Background file {i}/{len(files_data)} failed: '{result['filename']}' - {result['error']}")

        # Analyze results and set final status
        successful_count = len(processing_jobs[job_id]["results"])
        duplicate_errors = [e for e in processing_jobs[job_id]["errors"] if e.get("error_type") == "duplicate"]
        critical_errors = [e for e in processing_jobs[job_id]["errors"] if e.get("error_type") != "duplicate"]

        if critical_errors:
            processing_jobs[job_id]["status"] = "failed"
            error_details = critical_errors[0]
            processing_jobs[job_id]["error"] = error_details.get("error", "Processing failed")
            processing_jobs[job_id]["error_type"] = "critical"
            logger.error(
                f"Job {job_id} failed due to critical errors: {len(critical_errors)} critical, {len(duplicate_errors)} duplicates, {successful_count} successful")
        elif duplicate_errors and successful_count == 0:
            processing_jobs[job_id]["status"] = "failed"
            error_details = duplicate_errors[0]
            processing_jobs[job_id]["error"] = error_details.get("error", "Document already exists")
            processing_jobs[job_id]["error_type"] = "duplicate"
            logger.error(
                f"Job {job_id} failed - all documents were duplicates: {len(duplicate_errors)} duplicates, 0 new documents processed")
        elif duplicate_errors and successful_count > 0:
            processing_jobs[job_id]["status"] = "failed"
            error_details = duplicate_errors[0]
            processing_jobs[job_id][
                "error"] = f"Partial failure: {len(duplicate_errors)} document(s) were duplicates, {successful_count} processed successfully"
            processing_jobs[job_id]["error_type"] = "partial_duplicate"
            logger.error(
                f"Job {job_id} failed due to partial duplicates: {successful_count} successful, {len(duplicate_errors)} duplicates")
        else:
            processing_jobs[job_id]["status"] = "completed"
            logger.info(f"Job {job_id} completed successfully: {successful_count} files processed")

        processing_jobs[job_id]["processed_files"] = len(files_data)
        processing_jobs[job_id]["completed_at"] = datetime.now(timezone.utc).isoformat()

        logger.info(
            f"Background processing completed for job {job_id}: {len(processing_jobs[job_id]['results'])} successful, {len(processing_jobs[job_id]['errors'])} failed")

    except Exception as e:
        processing_jobs[job_id]["status"] = "failed"
        processing_jobs[job_id]["error"] = str(e)
        processing_jobs[job_id]["completed_at"] = datetime.now(timezone.utc).isoformat()
        logger.error(f"Background processing failed for job {job_id}: {e}")
