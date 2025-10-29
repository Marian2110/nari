import os
import sys

# Ensure backend root is on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.infrastructure.cache.redis_cache_service import RedisCache


def test_redis_cache_fallback_chunks_and_embeddings(monkeypatch):
    # Force fallback mode by preventing connection
    monkeypatch.setattr(RedisCache, "_connect", lambda self: None)
    cache = RedisCache()
    cache.is_connected = False

    # chunks
    ok = cache.cache_chunks("h", [{"c": 1}], ttl=60)
    assert ok is True
    chunks = cache.get_chunks("h")
    assert chunks == [{"c": 1}]

    # embeddings
    ok = cache.cache_embeddings("h2", [[0.1, 0.2]], ttl=60)
    assert ok is True
    emb = cache.get_embeddings("h2")
    assert emb == [[0.1, 0.2]]


def test_redis_cache_fallback_job_metadata(monkeypatch):
    monkeypatch.setattr(RedisCache, "_connect", lambda self: None)
    cache = RedisCache()
    cache.is_connected = False

    ok = cache.cache_job_metadata("jid", {"a": 1})
    assert ok is True
    meta = cache.get_job_metadata("jid")
    assert meta["a"] == 1
