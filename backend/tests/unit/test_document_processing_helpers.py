import os
import sys

# Ensure backend root is on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.document_processing_service import DocumentProcessingService


def _new_service():
    # Bypass __init__ to avoid heavy Docling setup
    svc = object.__new__(DocumentProcessingService)
    return svc


def test_parse_pages_field_variants():
    svc = _new_service()
    assert svc._parse_pages_field([1, 2]) == [1, 2]
    assert svc._parse_pages_field("[1, 3]") == [1, 3]
    assert svc._parse_pages_field("invalid") == []


def test_format_page_string_and_list():
    svc = _new_service()
    assert svc._format_page_list([1]) == "Page 1"
    assert svc._format_page_list([1, 5]) == "Pages 1-5"
    assert svc._format_page_string("[2, 4]") == "Pages 2-4"


def test_build_context_string_with_metadata():
    svc = _new_service()
    meta = {
        'pages': [1, 2],
        'headings': ['Capitol', 'Subsecțiune'],
        'content_type': 'table'
    }
    s = svc._build_context_string(meta)
    assert "Pages 1-2" in s
    assert "Capitol > Subsecțiune" in s
    assert "[Table]" in s


def test_analyze_content_type_text_based():
    svc = _new_service()

    class Chunk:
        def __init__(self, text):
            self.text = text
            self.meta = None

    assert svc._classify_by_text_analysis(Chunk("short")) == "header"
    assert svc._classify_by_text_analysis(Chunk("x" * 101)) == "text"


def test_extract_docling_metadata_no_meta():
    svc = _new_service()

    class Chunk:
        def __init__(self):
            self.meta = None

    assert svc._extract_docling_metadata(Chunk()) == {}
