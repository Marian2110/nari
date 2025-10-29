import os
import sys

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.job_processing.implementations.redis_processing_cache import RedisProcessingCache


class FakeRedisClient:
    def __init__(self):
        self.store = {}
        self.info_data = {"used_memory_human": "1M", "connected_clients": 1, "db0": {"keys": 3}}

    # Metadata ops
    def setex(self, key, ttl, value):
        self.store[key] = value
        return True

    def exists(self, key):
        return 1 if key in self.store else 0

    def delete(self, key):
        return 1 if self.store.pop(key, None) is not None else 0

    def ttl(self, key):
        return 60 if key in self.store else -2

    def expire(self, key, ttl):
        return True if key in self.store else False

    def info(self):
        return self.info_data


class FakeRedisCache:
    def __init__(self):
        self.redis_client = FakeRedisClient()
        self._chunks = {}
        self._emb = {}

    def cache_chunks(self, h, chunks):
        self._chunks[h] = chunks

    def get_chunks(self, h):
        return self._chunks.get(h)

    def cache_embeddings(self, h, embs):
        self._emb[h] = embs

    def get_embeddings(self, h):
        return self._emb.get(h)


def test_cache_and_get_chunks_and_embeddings():
    rc = RedisProcessingCache(redis_cache=FakeRedisCache(), default_ttl=10)
    rc.cache_chunks("abc", [{"page_content": "x", "metadata": {"content_type": "text"}}])
    rc.cache_embeddings("abc", [[0.1, 0.2]])

    assert rc.get_cached_chunks("abc")[0]["page_content"] == "x"
    assert rc.get_cached_embeddings("abc")[0] == [0.1, 0.2]


def test_clear_and_status_and_statistics_and_ttl():
    rc = RedisProcessingCache(redis_cache=FakeRedisCache(), default_ttl=10)
    rc.cache_chunks("abc", [{"page_content": "x", "metadata": {"content_type": "text"}}])
    rc.cache_embeddings("abc", [[0.1, 0.2]])

    # Simulate existence flags
    rc.redis_cache.redis_client.store[rc.chunks_prefix + "abc"] = "1"
    rc.redis_cache.redis_client.store[rc.embeddings_prefix + "abc"] = "1"
    status = rc.is_cached("abc")
    assert status["chunks"] is True and status["embeddings"] is True

    stats = rc.get_cache_statistics()
    assert "redis_memory_used" in stats

    assert rc.extend_cache_ttl("abc", 30) is True

    rc.clear_cache("abc")
    status2 = rc.is_cached("abc")
    assert status2["chunks"] is False or status2["embeddings"] is False
