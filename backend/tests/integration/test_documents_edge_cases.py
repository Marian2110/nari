import os
import sys
import types

from fastapi.testclient import TestClient

# Ensure backend root is on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import main
from app.core.dependencies import get_document_query_service
from app.api.endpoints import documents as docs_module


def test_search_with_content_type_filter(monkeypatch):
    class Q:
        def search_documents(self, query, k=5, filter_content_type=None):
            return [
                {"content": "t", "score": 0.9, "source": "s", "content_type": filter_content_type or "text",
                 "context": ""}
            ]

    main.app.dependency_overrides[get_document_query_service] = lambda: Q()
    try:
        client = TestClient(main.app)
        r = client.get("/api/v1/documents/search", params={"query": "x", "limit": 1, "content_type": "table"})
        assert r.status_code == 200
        assert r.json()["results"][0]["content_type"] == "table"
    finally:
        main.app.dependency_overrides.pop(get_document_query_service, None)


def test_versions_translated_only(monkeypatch):
    client = TestClient(main.app)
    files = [
        ("files", ("a.pdf", b"x", "application/pdf")),
        ("files", ("b.txt", b"y", "text/plain")),
    ]
    r = client.post("/api/v1/documents/upload", files=files)
    assert r.status_code == 400


def test_upload_translation_service_failure(monkeypatch):
    # Make EnhancedDocumentProcessingService creation raise
    monkeypatch.setattr(
        docs_module,
        "DocumentTranslationService",
        lambda *a, **k: (_ for _ in ()).throw(Exception("fail"))
    )
    client = TestClient(main.app)
    files = {
        "files": ("a.pdf", b"x", "application/pdf"),
        "enable_translation": (None, "true"),
    }
    r = client.post("/api/v1/documents/upload", files=files)
    assert r.status_code == 503
