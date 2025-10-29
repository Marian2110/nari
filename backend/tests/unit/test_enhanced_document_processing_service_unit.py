import os
import sys
from unittest.mock import AsyncMock, Mock

import pytest

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.enhanced_document_processing_service import EnhancedDocumentProcessingService
from app.infrastructure.translation.azure_document_translator import DocumentTranslationResult, TranslationStatus


@pytest.mark.asyncio
async def test_enhanced_processing_marks_chunks_translated_and_stores():
    base = Mock()
    # Base processing returns one chunk with metadata
    base.process_document.return_value = [{
        "page_content": "abc",
        "metadata": {"content_type": "text", "pages": [1], "has_tables": False, "has_formulas": False}
    }]
    base._embeddings.embed_documents.return_value = [[0.1, 0.2]]
    base.vector_store.add_documents.return_value = None

    # Translation service returns translated path and result
    tr = DocumentTranslationResult(job_id="j", status=TranslationStatus.SUCCEEDED, total_characters_charged=5)
    translation = Mock()
    translation.is_translation_enabled.return_value = True
    translation.translate_document_for_processing = AsyncMock(return_value=("/tmp/translated.pdf", tr))
    translation.cleanup_translation_artifacts = AsyncMock(return_value=None)
    translation.config.target_language = "ro"

    svc = EnhancedDocumentProcessingService(base_document_service=base, translation_service=translation,
                                            language_detector=None)
    stats = await svc.process_document_with_translation("/tmp/file.pdf")

    # Chunks flagged
    called_chunks = base.vector_store.add_documents.call_args[0][0]
    assert called_chunks[0]["metadata"].get("is_translated") is True

    # Stats reflect translation
    assert stats["translation"]["translation_performed"] is True
