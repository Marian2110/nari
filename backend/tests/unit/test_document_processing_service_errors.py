import os
import sys
from unittest.mock import patch

import pytest

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.document_processing_service import DocumentProcessingService, BlobStorageError


@pytest.mark.asyncio
async def test_add_document_to_vector_store_no_chunks():
    svc = DocumentProcessingService()
    with patch.object(svc, "process_document", return_value=[]):
        with pytest.raises(ValueError):
            # run sync func in thread to keep async test style
            import asyncio
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, lambda: svc.add_document_to_vector_store("dummy.pdf"))


def test_download_blob_to_temp_unavailable():
    with patch("app.application.services.document_processing_service.BlobStorageManager") as BM:
        bm_inst = BM.return_value
        bm_inst.is_available.return_value = False
        svc = DocumentProcessingService()
        with pytest.raises(BlobStorageError):
            svc.download_blob_to_temp("originals/doc.pdf")


def test_process_blob_unavailable_raises():
    with patch("app.application.services.document_processing_service.BlobStorageManager") as BM:
        bm_inst = BM.return_value
        bm_inst.is_available.return_value = False
        svc = DocumentProcessingService()
        with pytest.raises(BlobStorageError):
            svc.process_blob("originals/doc.pdf")
