import os
import time
from typing import List, Dict, Any

import pytest
from fastapi.testclient import TestClient

import main
from app.api.endpoints import documents as docs_module
from app.core.dependencies import (
    get_resilient_document_service,
    get_document_query_service,
)


class FakeResilientDocumentService:
    def __init__(self):
        self.calls: Dict[str, Any] = {}
        # Base service mimic for upload path in translation branch
        self.base_service = self

    # For non-translation path
    def process_document_resilient(self, file_path: str) -> Dict[str, Any]:
        self.calls.setdefault("processed", []).append(file_path)
        return {
            "file_name": os.path.basename(file_path),
            "chunks_created": 2,
            "processing_time_seconds": 0.01,
            "content_types": ["text"],
            "has_tables": False,
            "has_formulas": False,
            "total_pages": 1,
        }

    def upload_blob(self, file_path: str, blob_name: str) -> bool:
        self.calls.setdefault("uploads", []).append((file_path, blob_name))
        return True

    # Compat for documents endpoints
    def get_supported_formats(self) -> List[str]:
        return [".pdf", ".docx"]


class FakeQueryService:
    def __init__(self):
        self.docs: List[Dict[str, Any]] = [
            {"source": "doc1.pdf", "chunk_count": 2, "content_types": ["text"], "total_pages": 1},
            {"source": "doc2.pdf", "chunk_count": 3, "content_types": ["text"], "total_pages": 2},
        ]

    def list_documents(self):
        return self.docs

    def delete_document(self, name: str) -> int:
        before = len(self.docs)
        self.docs = [d for d in self.docs if d["source"] != name]
        return 1 if len(self.docs) != before else 0

    def search_documents(self, query: str, k: int = 5, filter_content_type=None):
        return [
            {
                "content": "alpha",
                "score": 0.9,
                "source": "doc1.pdf",
                "content_type": "text",
                "context": "Page 1"
            }
        ]

    def get_statistics(self):
        return {
            "total_documents": len(self.docs),
            "total_chunks": sum(d.get("chunk_count", 0) for d in self.docs),
            "content_type_distribution": {"text": sum(d.get("chunk_count", 0) for d in self.docs)},
            "file_type_distribution": {".pdf": len(self.docs)},
            "documents_with_tables": 0,
            "documents_with_formulas": 0,
            "average_chunks_per_document": 2,
        }

    def download_blob_to_temp(self, blob_name: str) -> str:
        # Create a temp file and return path
        path = f"/tmp/{os.path.basename(blob_name)}"
        with open(path, "wb") as f:
            f.write(b"dummy content")
        return path

    def get_blob_storage_manager(self):
        class _BlobClient:
            def __init__(self, exists=True):
                self._exists = exists

            def exists(self):
                return self._exists

            def get_blob_properties(self):
                class Props:
                    size = 12
                    last_modified = __import__('datetime').datetime.utcnow()

                return Props()

        class _Manager:
            container_name = "documents"

            def __init__(self):
                class _BSC:
                    def get_blob_client(self, container, blob):
                        # Assume both versions exist
                        return _BlobClient(exists=True)

                self.blob_service_client = _BSC()

        return _Manager()


@pytest.fixture(autouse=True)
def override_services():
    fake_resilient = FakeResilientDocumentService()
    fake_query = FakeQueryService()
    main.app.dependency_overrides[get_resilient_document_service] = lambda: fake_resilient
    main.app.dependency_overrides[get_document_query_service] = lambda: fake_query
    yield
    main.app.dependency_overrides.pop(get_resilient_document_service, None)
    main.app.dependency_overrides.pop(get_document_query_service, None)


def test_documents_list_and_delete():
    client = TestClient(main.app)

    # list
    r = client.get("/api/v1/documents/list")
    assert r.status_code == 200
    assert len(r.json()["documents"]) >= 2

    # delete existing
    r = client.delete("/api/v1/documents/doc1.pdf")
    assert r.status_code == 200
    assert r.json()["chunks_deleted"] == 1

    # delete non-existent
    r = client.delete("/api/v1/documents/does-not-exist.pdf")
    assert r.status_code == 404


def test_documents_download_and_versions():
    client = TestClient(main.app)

    # download original
    r = client.get("/api/v1/documents/download/doc2.pdf?version=original")
    assert r.status_code == 200
    assert r.content == b"dummy content"

    # versions
    r = client.get("/api/v1/documents/doc2.pdf/versions")
    assert r.status_code == 200
    data = r.json()
    assert data["versions"]["original"]["available"] is True
    assert data["versions"]["translated"]["available"] is True


def test_documents_upload_background_job():
    client = TestClient(main.app)

    files = {
        "files": ("file1.pdf", b"content", "application/pdf"),
    }
    r = client.post(
        "/api/v1/documents/upload",
        files=files,
    )
    assert r.status_code == 202
    job_id = r.json()["job_id"]

    # Poll status until completed or timeout
    for _ in range(50):
        s = client.get(f"/api/v1/documents/upload/status/{job_id}")
        assert s.status_code == 200
        status = s.json()["status"]
        if status in ("completed", "failed"):
            break
        time.sleep(0.05)
    assert status == "completed"

    # Cleanup job
    cr = client.delete(f"/api/v1/documents/upload/job/{job_id}")
    assert cr.status_code == 200


def test_documents_search_and_statistics():
    client = TestClient(main.app)
    rs = client.get("/api/v1/documents/search", params={"query": "alpha", "limit": 1})
    assert rs.status_code == 200
    assert len(rs.json()["results"]) == 1

    st = client.get("/api/v1/documents/statistics")
    assert st.status_code == 200
    assert st.json()["statistics"]["total_documents"] >= 1


def test_upload_unsupported_file_type():
    client = TestClient(main.app)
    files = {
        "files": ("file1.txt", b"content", "text/plain"),
    }
    r = client.post("/api/v1/documents/upload", files=files)
    assert r.status_code == 400
    assert "Unsupported file type" in r.json()["detail"]


def test_upload_duplicate_job_status(monkeypatch):
    class DupResilient(FakeResilientDocumentService):
        def process_document_resilient(self, file_path: str) -> Dict[str, Any]:
            raise ValueError(f"Document '{os.path.basename(file_path)}' already exists")

    # Override only for this test
    main.app.dependency_overrides[get_resilient_document_service] = lambda: DupResilient()

    try:
        client = TestClient(main.app)
        files = {
            "files": ("dup.pdf", b"content", "application/pdf"),
        }
        r = client.post("/api/v1/documents/upload", files=files)
        assert r.status_code == 202
        job_id = r.json()["job_id"]

        for _ in range(50):
            s = client.get(f"/api/v1/documents/upload/status/{job_id}")
            assert s.status_code == 200
            payload = s.json()
            if payload["status"] in ("completed", "failed"):
                break
            time.sleep(0.05)
        assert payload["status"] == "failed"
        assert payload.get("error_type") in ("duplicate", "partial_duplicate")
    finally:
        # Restore
        main.app.dependency_overrides.pop(get_resilient_document_service, None)


def test_job_status_not_found_and_cleanup_processing(monkeypatch):
    client = TestClient(main.app)

    # status 404
    r = client.get("/api/v1/documents/upload/status/unknown-id")
    assert r.status_code == 404

    # cleanup while processing should return 400
    docs_module.processing_jobs["job-processing"] = {
        "status": "processing",
        "total_files": 1,
        "processed_files": 0,
    }
    r = client.delete("/api/v1/documents/upload/job/job-processing")
    assert r.status_code == 400


def test_download_not_found(monkeypatch):
    class Q(FakeQueryService):
        def download_blob_to_temp(self, blob_name: str) -> str:
            raise Exception("not found")

    main.app.dependency_overrides[get_document_query_service] = lambda: Q()
    try:
        client = TestClient(main.app)
        r = client.get("/api/v1/documents/download/missing.pdf")
        assert r.status_code == 404
    finally:
        main.app.dependency_overrides.pop(get_document_query_service, None)
