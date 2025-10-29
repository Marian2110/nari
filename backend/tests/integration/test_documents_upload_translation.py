import os
import time

import pytest
from fastapi.testclient import TestClient

import main


class FakeEnhancedService:
    def __init__(self):
        class Base:
            def upload_blob(self, file_path: str, blob_name: str) -> bool:
                return True

        self.base_service = Base()

    def get_supported_formats(self):
        return [".pdf", ".docx"]

    async def process_document_with_translation(self, file_path: str):
        # Simulate translated processing stats structure expected by endpoint
        return {
            "file_name": os.path.basename(file_path),
            "chunks_created": 3,
            "processing_time_seconds": 0.02,
            "content_types": ["text"],
            "has_tables": False,
            "has_formulas": False,
            "total_pages": 1,
            "translation": {
                "translation_performed": True,
                "translation_status": "SUCCEEDED",
                "source_language": "en",
                "target_language": "ro",
                "characters_translated": 42,
                "translation_time_seconds": 0.01,
            },
            "file_paths": {
                "translated_file_path": file_path,
            },
            "blob_uploads": {}
        }


@pytest.fixture(autouse=True)
def override_enhanced(monkeypatch):
    # Inject a fake module for enhanced service so the local import resolves to our fake
    import types, sys
    fake_mod = types.SimpleNamespace(
        EnhancedDocumentProcessingService=lambda *args, **kwargs: FakeEnhancedService()
    )
    monkeypatch.setitem(sys.modules, 'app.application.services.enhanced_document_processing_service', fake_mod)
    yield


def test_documents_upload_with_translation_enabled():
    client = TestClient(main.app)

    files = {
        "files": ("file1.pdf", b"content", "application/pdf"),
        "enable_translation": (None, "true"),
    }

    r = client.post(
        "/api/v1/documents/upload",
        files=files,
    )
    assert r.status_code == 202
    job_id = r.json()["job_id"]

    # Poll until complete
    for _ in range(50):
        s = client.get(f"/api/v1/documents/upload/status/{job_id}")
        payload = s.json()
        if payload["status"] in ("completed", "failed"):
            break
        time.sleep(0.05)

    assert payload["status"] == "completed"
    assert payload["translation_enabled"] is True
    # Ensure translation summary exists
    completed = payload["completed_results"]["summary"]
    assert "translation_summary" in completed
