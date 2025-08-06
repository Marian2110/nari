import os
import shutil
from typing import List

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from fastapi.responses import JSONResponse, FileResponse

from app.dependencies import get_document_service, get_blob_sync_service
from app.services.blob_sync_service import BlobSyncService
from app.services.document_service import DocumentProcessingService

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


def _process_single_document(file: UploadFile, document_service: DocumentProcessingService) -> dict:
    """Process a single document and return result"""
    temp_dir = _create_temp_directory()
    file_path = None

    try:
        file_path = _save_uploaded_file(file, temp_dir)
        document_service.process_and_add_document(file_path)
        return {"success": True, "filename": file.filename}
    except Exception as e:
        return {"success": False, "filename": file.filename, "error": str(e)}
    finally:
        if file_path:
            _cleanup_temp_file(file_path)


@router.post("/documents/upload")
async def upload_document(
        file: UploadFile = File(...),
        document_service: DocumentProcessingService = Depends(get_document_service)
):
    """
    Upload a document and process it for the vector store

    Args:
        file: The document file to upload
        document_service: Document processing service dependency

    Returns:
        Confirmation message
    """
    import logging
    logging.info(f"📄 Starting upload for document: '{file.filename}' (size: {file.size} bytes)")

    result = _process_single_document(file, document_service)

    if result["success"]:
        logging.info(f"✅ Successfully processed and uploaded document: '{result['filename']}'")
        return JSONResponse(
            content={
                "message": f"Document {result['filename']} processed and added to the vector store"
            },
            status_code=200
        )
    else:
        logging.error(f"❌ Failed to process document '{result['filename']}': {result['error']}")
        raise HTTPException(
            status_code=500,
            detail=f"Error processing document: {result['error']}"
        )


@router.post("/documents/upload-batch")
async def upload_documents(
        files: List[UploadFile] = File(...),
        document_service: DocumentProcessingService = Depends(get_document_service)
):
    """
    Upload and process multiple documents

    Args:
        files: List of documents to upload
        document_service: Document processing service dependency

    Returns:
        Confirmation message with count of processed files
    """
    import logging
    logging.info(f"📁 Starting batch upload for {len(files)} documents")

    processed_files = []
    errors = []

    for i, file in enumerate(files, 1):
        logging.info(f"📄 Processing document {i}/{len(files)}: '{file.filename}'")
        result = _process_single_document(file, document_service)

        if result["success"]:
            processed_files.append(result["filename"])
            logging.info(f"✅ Document {i}/{len(files)} processed successfully: '{result['filename']}'")
        else:
            errors.append({"file": result["filename"], "error": result["error"]})
            logging.error(f"❌ Document {i}/{len(files)} failed: '{result['filename']}' - {result['error']}")

    logging.info(f"📁 Batch upload completed: {len(processed_files)} successful, {len(errors)} failed")
    return {
        "processed": processed_files,
        "failed": errors,
        "total_processed": len(processed_files),
        "total_failed": len(errors)
    }


@router.get("/documents/search")
async def search_documents(
        query: str,
        limit: int = 5,
        document_service: DocumentProcessingService = Depends(get_document_service)
):
    """
    Search for documents similar to the query

    Args:
        query: Search query
        limit: Maximum number of results to return

    Returns:
        List of relevant document chunks with similarity scores
        :param query:
        :param limit:
        :param document_service:
    """
    import logging
    logging.info(f"🔍 Searching documents with query: '{query}' (limit: {limit})")

    try:
        results = document_service.similarity_search(query, k=limit)
        logging.info(f"🔍 Found {len(results)} document matches for query: '{query}'")

        # Log top results for debugging
        for i, result in enumerate(results[:3], 1):
            score = result.get('score', 0) if isinstance(result, dict) else 0
            source = result.get('metadata', {}).get('source', 'Unknown') if isinstance(result, dict) else 'Unknown'
            logging.debug(f"🔍 Result {i}: {source} (score: {score:.3f})")

        return {"results": results}
    except Exception as e:
        logging.error(f"❌ Error searching documents with query '{query}': {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Error searching documents: {str(e)}"
        )


@router.get("/documents/list")
async def list_documents(
        document_service: DocumentProcessingService = Depends(get_document_service)
):
    """
    List all documents in the vector store

    Returns:
        List of all documents with their metadata
    """
    import logging
    logging.info("📁 Listing all documents in vector store")

    try:
        documents = document_service.list_all_documents()
        logging.info(f"📁 Found {len(documents)} documents in vector store")

        # Log document names for debugging
        for i, doc in enumerate(documents[:5], 1):  # Log first 5
            doc_name = doc.get('source', doc.get('filename', 'Unknown'))
            chunks = doc.get('chunk_count', 'Unknown')
            logging.debug(f"📁 Document {i}: {doc_name} ({chunks} chunks)")

        return {"documents": documents}
    except Exception as e:
        logging.error(f"❌ Error listing documents: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Error listing documents: {str(e)}"
        )


@router.get("/documents/download/{document_name:path}")
async def download_document(
        document_name: str,
        document_service: DocumentProcessingService = Depends(get_document_service)
):
    """
    Download a document from Azure Blob Storage
    
    Args:
        document_name: Name of the document to download
        
    Returns:
        File response with the document
        :param document_name:
        :param document_service:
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
