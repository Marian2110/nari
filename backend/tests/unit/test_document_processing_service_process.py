import os
import sys
from unittest.mock import Mock, patch

import pytest

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.document_processing_service import DocumentProcessingService


def _svc_with_patched_converter_and_chunker():
    svc = DocumentProcessingService()
    return svc


def test_process_document_conversion_failed():
    svc = _svc_with_patched_converter_and_chunker()

    class ConvRes:
        class Status:
            name = "FAILED"

        status = Status()
        document = object()

    with patch.object(svc, "_doc_converter", Mock(convert=Mock(return_value=ConvRes()))):
        with pytest.raises(ValueError):
            svc.process_document("/tmp/file.pdf")


def test_process_document_partial_success_builds_chunks():
    svc = _svc_with_patched_converter_and_chunker()

    class ConvOK:
        class Status:
            name = "PARTIAL_SUCCESS"

        status = Status()
        document = object()

    class FakeChunk:
        text = "content here"
        meta = None

    # chunker yields one chunk and contextualize returns text
    fake_chunker = Mock()
    fake_chunker.chunk.return_value = [FakeChunk()]
    fake_chunker.contextualize.return_value = "CTX content"

    with patch.object(svc, "_doc_converter", Mock(convert=Mock(return_value=ConvOK()))):
        with patch.object(svc, "_chunker", fake_chunker):
            # Simplify metadata building to avoid docling internals
            with patch.object(svc, "_build_chunk_metadata", return_value={"content_type": "text"}):
                chunks = svc.process_document("/tmp/file.pdf")
                assert len(chunks) == 1
                assert chunks[0]["page_content"] == "CTX content"


def test_analyze_content_type_element_types_and_text_header():
    svc = DocumentProcessingService()

    class Item:
        def __init__(self, label):
            self.label = label

    class Meta:
        def __init__(self, items=None, headings=None):
            self.doc_items = items or []
            self.headings = headings or []

    class C:
        def __init__(self, text=None, items=None):
            self.text = text
            self.meta = Meta(items=items)

    # element types prefers table
    chunk_table = C(text="x", items=[Item("table")])
    assert svc._analyze_content_type(chunk_table) == "table"

    # header by short text
    chunk_header = C(text="hi")
    assert svc._classify_by_text_analysis(chunk_header) == "header"

    # default text for longer
    chunk_text = C(text="a" * 120)
    assert svc._classify_by_text_analysis(chunk_text) == "text"
