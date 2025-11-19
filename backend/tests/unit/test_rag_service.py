import os
import sys
from typing import List, Dict, Any

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.rag_service import RAGService


class FakeQueryService:
    def __init__(self, results: List[Dict[str, Any]]):
        self._results = results

    def search_documents(self, query: str, k: int = 5, filter_content_type=None):
        return self._results[:k]


def test_preprocess_adds_persona_context():
    service = RAGService(query_service=FakeQueryService(results=[]))
    q = "Ce este energia?"
    out = service.preprocess_query(q, persona="profesor")
    assert out.startswith(q)
    # Test that educational pattern is applied for "ce este" queries
    assert "definiție" in out or "concept" in out or "explicare" in out


def test_enhance_prompt_with_context_returns_sources_when_scores_ok():
    results = [
        {"content": "A", "score": 0.9, "source": "doc1.pdf"},
        {"content": "B", "score": 0.8, "source": "doc2.pdf"},
    ]
    service = RAGService(query_service=FakeQueryService(results))

    data = service.enhance_prompt_with_context("fotosinteza", persona="elev")
    assert data["has_context"] is True
    assert isinstance(data["context"], str) and data["context"]
    assert len(data["sources"]) >= 1


def test_enhance_prompt_with_context_no_context_message_when_low_scores():
    results = [
        {"content": "A", "score": 0.2, "source": "doc1.pdf"},
        {"content": "B", "score": 0.19, "source": "doc2.pdf"},
    ]
    service = RAGService(query_service=FakeQueryService(results))

    data = service.enhance_prompt_with_context("fotosinteza", persona="elev")
    assert data["has_context"] is False
    assert data["no_context_message"]
