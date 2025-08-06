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
    result = _process_single_document(file, document_service)

    if result["success"]:
        return JSONResponse(
            content={
                "message": f"Document {result['filename']} processed and added to the vector store"
            },
            status_code=200
        )
    else:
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
    processed_files = []
    errors = []

    for file in files:
        result = _process_single_document(file, document_service)

        if result["success"]:
            processed_files.append(result["filename"])
        else:
            errors.append({"file": result["filename"], "error": result["error"]})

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
    try:
        results = document_service.similarity_search(query, k=limit)
        return {"results": results}
    except Exception as e:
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
    try:
        documents = document_service.list_all_documents()
        return {"documents": documents}
    except Exception as e:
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
    try:
        # Download the blob to a temporary file
        temp_file_path = document_service.download_blob_to_temp(document_name)

        # Get the filename for the response
        filename = os.path.basename(document_name)

        # Return the file as a response
        return FileResponse(
            path=temp_file_path,
            filename=filename,
            media_type='application/octet-stream'
        )

    except Exception as e:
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
    try:
        result = blob_sync_service.sync_blobs()
        return JSONResponse(content=result, status_code=200)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
