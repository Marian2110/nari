import os
import sys

import pytest

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.infrastructure.database.postgres_vector_service import PostgresVectorStore


class FakeSession:
    def __init__(self, raise_on_execute: bool = True):
        self.raise_on_execute = raise_on_execute

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, *args, **kwargs):
        if self.raise_on_execute:
            raise RuntimeError("db execute failed")
        return None


class FakeSessionFactory:
    def __call__(self, *args, **kwargs):
        return FakeSession()


@pytest.fixture
def vector_store(monkeypatch):
    # Avoid real DB initialization
    monkeypatch.setattr(PostgresVectorStore, "_initialize_database", lambda self: None)
    store = PostgresVectorStore()
    # Patch SessionLocal to our fake
    store.SessionLocal = FakeSessionFactory()
    return store


def test_similarity_search_error_raises(vector_store):
    with pytest.raises(RuntimeError):
        vector_store.similarity_search_with_relevance_scores([0.1, 0.2, 0.3], k=3)


def test_get_statistics_aggregated_error_raises(vector_store):
    with pytest.raises(RuntimeError):
        vector_store.get_statistics_aggregated()


def test_get_documents_summary_aggregated_error_raises(vector_store):
    with pytest.raises(RuntimeError):
        vector_store.get_documents_summary_aggregated()
