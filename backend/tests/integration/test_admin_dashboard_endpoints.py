import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Dict
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import main
from app.core import dependencies as deps


class FakeResilientService:
    def __init__(self, base_dir: Path):
        self.cache_dir = base_dir / "cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        # Subdirs
        (self.cache_dir / "chunks").mkdir(exist_ok=True)
        (self.cache_dir / "embeddings").mkdir(exist_ok=True)
        (self.cache_dir / "jobs").mkdir(exist_ok=True)
        self.queue_dir = base_dir / "queue"
        self.queue_dir.mkdir(exist_ok=True)
        self.dlq_dir = base_dir / "dlq"
        self.dlq_dir.mkdir(exist_ok=True)
        # Expose subdir paths like service expects
        self.chunks_cache_dir = self.cache_dir / "chunks"
        self.embeddings_cache_dir = self.cache_dir / "embeddings"
        self.jobs_cache_dir = self.cache_dir / "jobs"

    def get_processing_stats(self) -> Dict[str, Any]:
        return {
            "queued_jobs": 1,
            "dlq_jobs": 0,
            "cache_connected": True,
            "cache_keys": 5,
            "memory_usage": "10MB",
        }

    def process_retry_queue(self) -> Dict[str, Any]:
        return {"processed": 2, "remaining": 0}

    def cleanup_old_cache(self, days: int) -> int:
        return 3


@pytest.fixture
def client():
    return TestClient(main.app)


def override_services(fake_service, fake_query):
    main.app.dependency_overrides[deps.get_resilient_document_service] = lambda: fake_service
    main.app.dependency_overrides[deps.get_document_query_service] = lambda: fake_query


def clear_overrides():
    main.app.dependency_overrides.pop(deps.get_resilient_document_service, None)
    main.app.dependency_overrides.pop(deps.get_document_query_service, None)


def test_admin_dashboard_cache_hit_returns_cached(client, monkeypatch):
    from app.application.services.admin_dashboard_service import AdminDashboardService

    cached = {"dashboard": {"system_health": {"score": 100}}, "summary": "cached"}

    async def fake_get_cached(self, key):
        return cached

    monkeypatch.setattr(AdminDashboardService, "get_cached_stats", fake_get_cached)
    resp = client.get("/api/v1/documents/admin/dashboard")
    assert resp.status_code == 200
    assert resp.json() == cached


def test_admin_dashboard_cache_miss_builds_and_sets_cache(client, monkeypatch):
    from app.application.services.admin_dashboard_service import AdminDashboardService

    async def fake_get_none(self, key):
        return None

    monkeypatch.setattr(AdminDashboardService, "get_cached_stats", fake_get_none)
    set_calls = {}

    async def _set(self, cache_key, data, ttl_seconds=300):
        set_calls["called"] = True

    monkeypatch.setattr(AdminDashboardService, "set_cached_stats", _set)

    with TemporaryDirectory() as td:
        base = Path(td)
        service = FakeResilientService(base)
        # Create some files for cache size calc
        for p in [service.chunks_cache_dir / "a.bin", service.embeddings_cache_dir / "b.bin"]:
            p.write_bytes(b"x" * 10)

        fake_query = Mock()
        fake_query.get_statistics.return_value = {
            "total_documents": 1,
            "total_chunks": 2,
            "content_type_distribution": {"text": 2},
            "documents_with_tables": 0,
            "documents_with_formulas": 0,
        }

        try:
            override_services(service, fake_query)
            resp = client.get("/api/v1/documents/admin/dashboard")
            assert resp.status_code == 200
            body = resp.json()
            assert body["dashboard"]["queue_status"]["retry_queue_count"] == 1
            assert set_calls.get("called") is True
        finally:
            clear_overrides()


def test_cache_info_uses_fs_and_returns_details(client):
    with TemporaryDirectory() as td:
        base = Path(td)
        service = FakeResilientService(base)
        # Create files to count
        (service.chunks_cache_dir / "c1.json").write_text("{}")
        (service.embeddings_cache_dir / "e1.bin").write_bytes(b"12345")
        (service.jobs_cache_dir / "j1.json").write_text("{}")

        try:
            override_services(service, Mock())
            resp = client.get("/api/v1/documents/admin/cache-info")
            assert resp.status_code == 200
            data = resp.json()
            assert data["cache_overview"]["enabled"] is True
            assert "chunks" in data["cache_details"]
        finally:
            clear_overrides()


def test_queue_status_reads_retry_and_dlq_jobs(client):
    with TemporaryDirectory() as td:
        base = Path(td)
        service = FakeResilientService(base)
        # Create queue and dlq job files
        (service.queue_dir / "q1.json").write_text(json.dumps({"job_id": "q1", "file_name": "f1", "status": "queued"}))
        (service.dlq_dir / "d1.json").write_text(json.dumps({"job_id": "d1", "file_name": "f2", "status": "failed"}))

        try:
            override_services(service, Mock())
            resp = client.get("/api/v1/documents/admin/queue-status")
            assert resp.status_code == 200
            pl = resp.json()
            assert pl["queue_overview"]["retry_queue_count"] >= 1
            assert pl["queue_overview"]["dead_letter_queue_count"] >= 1
            assert len(pl["sample_jobs"]["retry_queue"]) >= 1
            assert len(pl["sample_jobs"]["dead_letter_queue"]) >= 1
        finally:
            clear_overrides()


def test_retry_queue_endpoint_success(client):
    with TemporaryDirectory() as td:
        service = FakeResilientService(Path(td))
        try:
            override_services(service, Mock())
            resp = client.post("/api/v1/documents/admin/retry-queue")
            assert resp.status_code == 200
            assert resp.json()["message"]
        finally:
            clear_overrides()


def test_cleanup_cache_endpoint_success(client):
    with TemporaryDirectory() as td:
        service = FakeResilientService(Path(td))
        try:
            override_services(service, Mock())
            resp = client.post("/api/v1/documents/admin/cleanup-cache", params={"days": 3})
            assert resp.status_code == 200
            assert resp.json()["cleanup_stats"]["files_removed"] == 3
        finally:
            clear_overrides()


def test_list_all_upload_jobs_summary(client, monkeypatch):
    from app.api.endpoints.background.document_processor import processing_jobs

    # Populate processing_jobs
    processing_jobs.clear()
    processing_jobs["j1"] = {
        "status": "completed",
        "total_files": 2,
        "processed_files": 2,
        "results": [{}, {}],
        "errors": [],
        "started_at": "2025-01-01T00:00:00Z",
        "completed_at": "2025-01-01T00:10:00Z",
        "current_file": "",
        "translation_enabled": False,
    }
    processing_jobs["j2"] = {
        "status": "failed",
        "total_files": 1,
        "processed_files": 1,
        "results": [],
        "errors": [{"filename": "x", "error": "y"}],
        "started_at": "2025-01-02T00:00:00Z",
        "completed_at": "2025-01-02T00:10:00Z",
        "current_file": "",
        "translation_enabled": True,
    }

    resp = client.get("/api/v1/documents/upload/jobs")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["summary"]["total_jobs"] == 2
    assert payload["summary"]["status_counts"]["completed"] == 1
    assert payload["summary"]["status_counts"]["failed"] == 1
