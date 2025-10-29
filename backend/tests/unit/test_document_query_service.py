import os
import sys

# Ensure backend root is on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.document_query_service import DocumentQueryService


class BaseServiceFake:
    def __init__(self):
        self.called = {}

    def search_documents(self, query, k=5, filter_content_type=None):
        self.called['search'] = (query, k, filter_content_type)
        return [{"content": "x", "score": 0.9, "source": "doc"}]

    def list_documents(self):
        self.called['list'] = True
        return [{"source": "doc", "chunk_count": 1}]

    def get_statistics(self):
        self.called['stats'] = True
        return {"total_documents": 1, "total_chunks": 1, "content_type_distribution": {"text": 1},
                "file_type_distribution": {".pdf": 1}, "documents_with_tables": 0, "documents_with_formulas": 0,
                "average_chunks_per_document": 1}

    def delete_document(self, name):
        self.called['delete'] = name
        return 1

    def download_blob_to_temp(self, blob_name: str):
        self.called['download'] = blob_name
        return f"/tmp/{os.path.basename(blob_name)}"

    def get_supported_formats(self):
        return [".pdf"]


def test_document_query_service_delegates_calls():
    base = BaseServiceFake()
    svc = DocumentQueryService(vector_store=None, base_service=base)

    res = svc.search_documents("q", k=2)
    assert base.called['search'] == ("q", 2, None)
    assert isinstance(res, list) and res

    docs = svc.list_documents()
    assert base.called['list'] is True and isinstance(docs, list)

    stats = svc.get_statistics()
    assert base.called['stats'] is True and stats['total_documents'] == 1

    deleted = svc.delete_document("doc")
    assert base.called['delete'] == "doc" and deleted == 1

    path = svc.download_blob_to_temp("originals/doc")
    assert base.called['download'] == "originals/doc" and path.endswith("doc")
