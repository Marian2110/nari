import os
import sys
from unittest.mock import Mock

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.document_processing_service import DocumentProcessingService


def test_list_documents_fallback_when_aggregated_fails():
    svc = DocumentProcessingService()
    vs = Mock()
    vs.get_documents_summary_aggregated.side_effect = RuntimeError("fail")
    vs.get_all_documents.return_value = [
        {"source": "a.pdf", "file_type": ".pdf", "content_type": "text", "pages": [1], "has_tables": False,
         "has_formulas": False},
        {"source": "a.pdf", "file_type": ".pdf", "content_type": "table", "pages": [2], "has_tables": True,
         "has_formulas": False},
        {"source": "b.pdf", "file_type": ".pdf", "content_type": "text", "pages": [1, 2], "has_tables": False,
         "has_formulas": True},
    ]
    svc.set_vector_store(vs)

    out = svc.list_documents()
    assert any(d["source"] == "a.pdf" for d in out)
    assert any(d["has_tables"] for d in out)


def test_get_statistics_fallback_when_aggregated_fails():
    svc = DocumentProcessingService()
    vs = Mock()
    vs.get_statistics_aggregated.side_effect = RuntimeError("no agg")
    vs.get_all_documents.return_value = [
        {"source": "a.pdf", "file_type": ".pdf", "content_type": "text", "pages": [1], "has_tables": False,
         "has_formulas": False},
        {"source": "b.pdf", "file_type": ".pdf", "content_type": "text", "pages": [2], "has_tables": True,
         "has_formulas": False},
    ]
    svc.set_vector_store(vs)

    stats = svc.get_statistics()
    assert stats["total_documents"] == 2
    assert stats["documents_with_tables"] == 1
