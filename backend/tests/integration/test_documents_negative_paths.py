import os
import sys
import time

import pytest
from fastapi.testclient import TestClient

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import main
from app.core.dependencies import get_resilient_document_service


class MixedResilientService:
    def __init__(self):
        self.base_service = self  # for upload_blob availability

    def get_supported_formats(self):
        return [".pdf"]

    def upload_blob(self, file_path: str, blob_name: str) -> bool:
        return True

    def process_document_resilient(self, file_path: str):
        # Success for file1, duplicate for file2
        name = os.path.basename(file_path)
        if name.startswith("file1"):
            return {"file_name": name, "chunks_created": 1, "processing_time_seconds": 0.01,
                    "content_types": ["text"], "has_tables": False, "has_formulas": False, "total_pages": 1}
        raise ValueError(f"Document '{name}' already exists")


@pytest.fixture
def client():
    return TestClient(main.app)


def test_admin_dashboard_processing_stats_error(client, monkeypatch):
    class BadService:
        def get_processing_stats(self):
            raise RuntimeError("oops")

    def override():
        return BadService()

    # Override only resilient in this call
    main.app.dependency_overrides[get_resilient_document_service] = override
    try:
        r = client.get("/api/v1/documents/admin/dashboard")
        assert r.status_code == 200
        payload = r.json()
        assert "processing_stats" in payload["dashboard"]
    finally:
        main.app.dependency_overrides.pop(get_resilient_document_service, None)


def test_upload_multiple_files_partial_duplicate(client):
    # Override resilient to mixed service
    main.app.dependency_overrides[get_resilient_document_service] = lambda: MixedResilientService()
    try:
        files = [
            ("files", ("file1.pdf", b"x", "application/pdf")),
            ("files", ("file2.pdf", b"y", "application/pdf")),
        ]
        r = client.post("/api/v1/documents/upload", files=files)
        assert r.status_code == 202
        job_id = r.json()["job_id"]
        # Poll
        status = None
        for _ in range(60):
            s = client.get(f"/api/v1/documents/upload/status/{job_id}")
            status = s.json()["status"]
            if status in ("completed", "failed"):
                break
            time.sleep(0.05)
        assert status == "failed"
        payload = client.get(f"/api/v1/documents/upload/status/{job_id}").json()
        assert payload.get("error_type") in ("partial_duplicate", "duplicate")
    finally:
        main.app.dependency_overrides.pop(get_resilient_document_service, None)
