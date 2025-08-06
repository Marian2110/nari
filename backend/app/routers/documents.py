"""
Router for document management endpoints
"""
import os
import shutil
from functools import lru_cache
from typing import List

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from fastapi.responses import JSONResponse

from app.services.blob_sync_service import BlobSyncService
from app.services.document_service import DocumentProcessingService

router = APIRouter(tags=["documents"])


@lru_cache(maxsize=None)
def get_document_service() -> DocumentProcessingService:
    """Provides a singleton instance of DocumentProcessingService."""
    return DocumentProcessingService()


def get_blob_sync_service(
        doc_service: DocumentProcessingService = Depends(get_document_service)
) -> BlobSyncService:
    """
    Provides an instance of BlobSyncService, injecting its dependencies.
    """
    return BlobSyncService(document_service=doc_service)


@router.post("/documents/upload")
async def upload_document(
        file: UploadFile = File(...),
        document_service: DocumentProcessingService = Depends(get_document_service)
):
    """
    Upload a document and process it for the vector store

    Args:
        file: The document file to upload

    Returns:
        Confirmation message
        :param file:
        :param document_service:
    """
    temp_dir = "data/temp_documents"
    os.makedirs(temp_dir, exist_ok=True)

    try:
        with open(file.filename, "wb") as f:
            shutil.copyfileobj(file.file, f)

        document_service.process_and_add_document(file.filename)

        os.remove(file.filename)

        return JSONResponse(
            content={
                "message": f"Document {file.filename} processed and added to the vector store"
            },
            status_code=200
        )

    except Exception as e:
        if os.path.exists(file.filename):
            os.remove(file.filename)

        raise HTTPException(
            status_code=500,
            detail=f"Error processing document: {str(e)}"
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

    Returns:
        Confirmation message with count of processed files
        :param files:
        :param document_service:
    """
    temp_dir = "data/temp_documents"
    os.makedirs(temp_dir, exist_ok=True)

    processed_files = []
    errors = []

    for file in files:
        try:
            with open(file.filename, "wb") as f:
                shutil.copyfileobj(file.file, f)

            document_service.process_and_add_document(file.filename)
            processed_files.append(file.filename)

            os.remove(file.filename)

        except Exception as e:
            if os.path.exists(file.filename):
                os.remove(file.filename)

            errors.append({"file": file.filename, "error": str(e)})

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
