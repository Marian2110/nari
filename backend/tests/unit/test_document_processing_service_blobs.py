import os
import sys

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import app.application.services.document_processing_service as dps_module
from app.application.services.document_processing_service import DocumentProcessingService


def test_list_blobs_exception_returns_empty(monkeypatch):
    class BM:
        def __init__(self, *a, **k):
            raise RuntimeError("x")

    monkeypatch.setattr(dps_module, "BlobStorageManager", BM)
    svc = DocumentProcessingService()
    out = svc.list_blobs("prefix")
    assert out == []


def test_upload_blob_exception_returns_false(monkeypatch):
    class BM:
        def __init__(self, *a, **k):
            pass

        def is_available(self):
            return True

        def upload_blob(self, *a, **k):
            raise RuntimeError("x")

    monkeypatch.setattr(dps_module, "BlobStorageManager", BM)
    svc = DocumentProcessingService()
    ok = svc.upload_blob("/tmp/a", "b")
    assert ok is False
