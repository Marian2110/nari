import os
import sys

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import main
from app.api.endpoints import health as health_ep
from app.core.dependencies import get_resilient_document_service
from app.infrastructure.cache import redis_cache_service as cache_mod

try:
    from testcontainers.postgres import PostgresContainer
    from testcontainers.redis import RedisContainer
except Exception:  # pragma: no cover
    PostgresContainer = None
    RedisContainer = None


@pytest.mark.skipif(PostgresContainer is None or RedisContainer is None, reason="testcontainers not available")
def test_health_detailed_with_testcontainers(monkeypatch):
    # Start Postgres and Redis containers
    with PostgresContainer("postgres:16-alpine") as pg, RedisContainer("redis:7.2-alpine") as rc:
        pg_url = pg.get_connection_url()
        r_host, r_port = rc.get_container_host_ip(), rc.get_exposed_port(6379)

        # Patch health endpoint DB engine to container engine
        engine = create_engine(pg_url)
        monkeypatch.setattr(health_ep, "engine", engine, raising=True)

        # Patch Redis settings for cache module and reset singleton
        monkeypatch.setattr(cache_mod, "_cache_instance", None, raising=False)
        cache_mod.settings.REDIS_HOST = r_host
        cache_mod.settings.REDIS_PORT = int(r_port)
        cache_mod.settings.REDIS_SSL = False

        # App client
        client = TestClient(main.app)
        resp = client.get("/api/v1/health/detailed")
        assert resp.status_code == 200
        payload = resp.json()
        assert payload["services"]["database"]["status"] == "connected"
        assert payload["services"]["redis"]["status"] == "connected"


def test_documents_admin_dashboard_with_fake_service(monkeypatch):
    class FakeResilientService:
        def get_processing_stats(self):
            return {
                "cache_type": "redis",
                "cache_connected": True,
                "queued_jobs": 0,
                "dlq_jobs": 0,
            }

        def get_statistics(self):
            return {
                "total_documents": 1,
                "total_chunks": 10,
            }

        def get_supported_formats(self):
            return [".pdf", ".docx"]

    # Override dependency to return fake service
    main.app.dependency_overrides[get_resilient_document_service] = lambda: FakeResilientService()

    client = TestClient(main.app)
    resp = client.get("/api/v1/documents/admin/dashboard")
    assert resp.status_code == 200
    data = resp.json()
    assert "dashboard" in data
    assert data["dashboard"]["processing_stats"]["cache_connected"] is True
    assert data["dashboard"]["document_stats"]["total_documents"] >= 0
