import os
import sys

# Ensure backend root is on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.document_processing_service import DocumentProcessingService


def _svc_with_vector_store(fake_vs):
    svc = object.__new__(DocumentProcessingService)
    svc._vector_store = fake_vs
    return svc


def test_list_documents_fallback(monkeypatch):
    class VS:
        def get_documents_summary_aggregated(self):
            raise Exception("agg fail")

        def get_all_documents(self):
            return [
                {"source": "s1", "content_type": "text", "pages": [1], "has_tables": False, "has_formulas": False},
                {"source": "s1", "content_type": "text", "pages": [2], "has_tables": False, "has_formulas": False},
            ]

    svc = _svc_with_vector_store(VS())
    docs = svc.list_documents()
    assert isinstance(docs, list) and docs[0]['source'] == 's1'


def test_get_statistics_fallback(monkeypatch):
    class VS:
        def get_statistics_aggregated(self):
            raise Exception("agg fail")

        def get_all_documents(self):
            return [
                {"source": "a", "content_type": "text", "file_type": ".pdf", "has_tables": False, "has_formulas": True},
                {"source": "b", "content_type": "text", "file_type": ".pdf", "has_tables": True, "has_formulas": False},
            ]

    svc = _svc_with_vector_store(VS())
    stats = svc.get_statistics()
    assert stats['total_documents'] == 2 and stats['total_chunks'] == 2


def test_delete_document_with_blob(monkeypatch):
    deleted = {}

    class VS:
        def delete_documents_by_source(self, sources):
            deleted['count'] = 2
            return 2

    # Fake blob manager used inside _delete_blob_if_exists
    import app.application.services.document_processing_service as m
    class BM:
        def __init__(self, conn, cont):
            self.conn = conn;
            self.cont = cont

        def is_available(self): return True

        def delete_blob(self, name): return True

    monkeypatch.setattr(m, 'BlobStorageManager', BM)

    svc = _svc_with_vector_store(VS())
    count = svc.delete_document('doc.pdf')
    assert count == 2 and deleted['count'] == 2
