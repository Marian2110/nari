import os
import sys
from unittest.mock import Mock, patch

import pytest

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.document_processing_service import DocumentProcessingService


def test_search_documents_filters_and_builds_context():
    svc = DocumentProcessingService()
    with patch.object(svc._embeddings, "embed_query", return_value=[0.1, 0.2, 0.3]):
        vs = Mock()
        vs.similarity_search_with_relevance_scores.return_value = [
            ({
                 'page_content': 'tab results',
                 'metadata': {
                     'source': 'doc1.pdf',
                     'content_type': 'table',
                     'pages': [1, 2],
                     'headings': ['Sec', 'Sub'],
                     'has_tables': True,
                     'has_formulas': False,
                 }
             }, 0.92),
            ({
                 'page_content': 'text results',
                 'metadata': {
                     'source': 'doc2.pdf',
                     'content_type': 'text',
                     'pages': [3]
                 }
             }, 0.88)
        ]
        svc.set_vector_store(vs)

        results = svc.search_documents("q", k=1, filter_content_type="table")
        assert len(results) == 1
        r = results[0]
        assert r["content_type"] == "table"
        assert "Pages 1-2" in r["context"]
        assert "Sec > Sub" in r["context"]
        assert "[Table]" in r["context"]


def test_search_documents_embed_query_error_raises():
    svc = DocumentProcessingService()
    with patch.object(svc._embeddings, "embed_query", side_effect=RuntimeError("embed fail")):
        with pytest.raises(RuntimeError):
            svc.search_documents("q")
