import os
import sys

# Ensure backend root is on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.job_processing.job_processing_factory import JobProcessingFactory
from app.application.services.job_processing.implementations.redis_job_manager import RedisJobManager
from app.application.interfaces.job_processing_interfaces import ProcessingStatus


class FakeRedisClient:
    def __init__(self):
        self.sets = {}
        self.kv = {}

    # set operations
    def sadd(self, key, value):
        # store as bytes like real redis
        bval = value.encode() if isinstance(value, str) else value
        self.sets.setdefault(key, set()).add(bval)

    def smembers(self, key):
        return self.sets.get(key, set())

    def srem(self, key, value):
        bval = value.encode() if isinstance(value, str) else value
        if key in self.sets:
            self.sets[key].discard(bval)

    def delete(self, key):
        # simulate delete of metadata key
        self.kv.pop(key, None)


class FakeRedisCache:
    def __init__(self):
        self.redis_client = FakeRedisClient()
        self.meta = {}

    def cache_job_metadata(self, job_id: str, metadata: dict):
        self.meta[job_id] = metadata
        self.redis_client.kv[f"job:metadata:{job_id}"] = metadata

    def get_job_metadata(self, job_id: str):
        return self.meta.get(job_id)


def test_redis_job_manager_flow(monkeypatch, tmp_path):
    # Patch get_redis_cache to return our fake
    import types, sys
    fake_mod = types.SimpleNamespace(get_redis_cache=lambda: FakeRedisCache())
    monkeypatch.setitem(sys.modules, 'app.infrastructure.cache.redis_cache_service', fake_mod)

    fac = JobProcessingFactory()
    mgr = fac.create_job_manager()
    assert isinstance(mgr, RedisJobManager)

    # Create a temp file to hash
    file_path = tmp_path / "a.pdf"
    file_path.write_bytes(b"content")

    job = mgr.create_job(str(file_path))
    assert job.job_id

    # Update status
    mgr.update_job_status(job.job_id, ProcessingStatus.PROCESSING)
    jobs_processing = mgr.get_jobs_by_status(ProcessingStatus.PROCESSING)
    assert any(j.job_id == job.job_id for j in jobs_processing)

    # Complete and cleanup
    mgr.update_job_status(job.job_id, ProcessingStatus.COMPLETED)
    cleaned = mgr.cleanup_completed_jobs(older_than_hours=0)
    assert isinstance(cleaned, int)
