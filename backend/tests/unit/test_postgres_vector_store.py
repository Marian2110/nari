import os
import sys
from types import SimpleNamespace

# Ensure backend root is on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import datetime

from app.infrastructure.database.postgres_vector_service import PostgresVectorStore


class FakeResultRow(SimpleNamespace):
    pass


class FakeResultSet:
    def __init__(self, rows):
        self._rows = rows

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return self._rows

    def __iter__(self):
        return iter(self._rows)


class FakeSession:
    def __init__(self, execute_map=None, query_all=None, delete_count=0, count=0):
        self._execute_map = execute_map or {}
        self._query_all = query_all or []
        self._delete_count = delete_count
        self._count = count
        self._executed = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, query, params=None):
        # Return mapping based on simple key
        key = len(self._executed)
        self._executed.append((query, params))
        return FakeResultSet(self._execute_map.get(key, []))

    def query(self, model=None):
        class Q:
            def __init__(self, outer):
                self.outer = outer

            def all(self):
                return self.outer._query_all

            def filter(self, *_args, **_kwargs):
                class F:
                    def __init__(self, outer):
                        self.outer = outer

                    def delete(self, synchronize_session=False):
                        return self.outer._delete_count

                return F(self.outer)

            def count(self):
                return self.outer._count

        return Q(self)

    def commit(self):
        pass


class FakeSessionLocal:
    def __init__(self, session):
        self._session = session

    def __call__(self):
        return self._session


def _pvs_with_session(session):
    pvs = object.__new__(PostgresVectorStore)
    pvs.engine = None
    pvs.SessionLocal = FakeSessionLocal(session)
    return pvs


def test_similarity_search_with_relevance_scores_maps_rows():
    rows = [
        FakeResultRow(id='1', content='A', metadata_source='s1', metadata_file_type='.pdf', metadata_json="{'x':1}",
                      similarity_score=0.9),
        FakeResultRow(id='2', content='B', metadata_source='s2', metadata_file_type='.pdf', metadata_json="{}",
                      similarity_score=0.8),
    ]
    session = FakeSession(execute_map={0: rows})
    pvs = _pvs_with_session(session)
    out = pvs.similarity_search_with_relevance_scores([0.1, 0.2], k=2)
    assert len(out) == 2
    doc, score = out[0]
    assert score == 0.9 and doc['metadata']['source'] == 's1'


def test_get_all_documents_parses_metadata_json():
    class D(SimpleNamespace):
        pass

    docs = [
        D(id='1', content='C', metadata_source='s', metadata_file_type='.pdf', created_at=datetime.datetime.utcnow(),
          metadata_json="{'headings':['A']}")
    ]
    session = FakeSession(query_all=docs)
    pvs = _pvs_with_session(session)
    out = pvs.get_all_documents()
    assert out and out[0]['source'] == 's'


def test_delete_documents_by_source_returns_count():
    session = FakeSession(delete_count=3)
    pvs = _pvs_with_session(session)
    assert pvs.delete_documents_by_source(['a']) == 3


def test_get_statistics_aggregated_uses_sql_aggregations():
    basic_row = FakeResultRow(total_documents=2, total_chunks=5, documents_with_tables=1, documents_with_formulas=1)
    content_rows = [FakeResultRow(content_type='text', count=5)]
    file_rows = [FakeResultRow(file_type='.pdf', count=5)]
    session = FakeSession(execute_map={0: [basic_row], 1: content_rows, 2: file_rows})
    pvs = _pvs_with_session(session)
    stats = pvs.get_statistics_aggregated()
    assert stats['total_documents'] == 2 and stats['total_chunks'] == 5


def test_get_documents_summary_aggregated_maps_rows():
    now = datetime.datetime.utcnow()
    row = FakeResultRow(source='s', file_type='.pdf', chunk_count=3, created_at=now, is_translated=True,
                        content_types='text', min_page=1, max_page=2, has_tables=False, has_formulas=True)
    session = FakeSession(execute_map={0: [row]})
    pvs = _pvs_with_session(session)
    docs = pvs.get_documents_summary_aggregated()
    assert docs and docs[0]['source'] == 's'
