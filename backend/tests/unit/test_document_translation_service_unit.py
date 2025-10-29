import os
import sys
from unittest.mock import AsyncMock, Mock

import pytest

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.document_translation_service import DocumentTranslationService, DocumentTranslationConfig
from app.infrastructure.translation.azure_document_translator import DocumentTranslationResult, TranslationStatus
import app.application.services.document_translation_service as dts_module


def _service(enabled=True):
    cfg = DocumentTranslationConfig(enabled=enabled, target_language="ro")
    svc = DocumentTranslationService(blob_storage_service=Mock(), config=cfg)
    # Force translator present for tests by patching _is_translator_configured result via direct assignment
    svc.translator = Mock()
    return svc


@pytest.mark.asyncio
async def test_should_translate_rules_ext_and_same_language(monkeypatch):
    svc = _service()
    # Unsupported extension
    ok, reason = await svc.should_translate_document("/tmp/file.xyz", detected_language="en")
    assert ok is False and "not supported" in reason

    # Same as target
    svc.config.supported_formats.append(".pdf")
    svc.config.target_language = "en"
    ok2, reason2 = await svc.should_translate_document("/tmp/file.pdf", detected_language="en")
    assert ok2 is False and "already" in reason2


@pytest.mark.asyncio
async def test_translate_document_success_downloads_and_returns_translated(monkeypatch):
    svc = _service()
    svc.config.supported_formats.append(".pdf")

    # Prepare translation result
    tr = DocumentTranslationResult(job_id="j", status=TranslationStatus.SUCCEEDED, total_characters_charged=10)
    tr.target_blob_name = "temp-translation/target/abc_translated_file.pdf"

    # Patch translator path
    async def fake_translate_single(*a, **k):
        return tr

    svc.translator.translate_single_document = AsyncMock(side_effect=fake_translate_single)

    # Ensure upload/download
    svc.blob_storage.upload_blob = Mock(return_value=True)
    # Managed identity URL parsing: set BlobEndpoint in settings
    monkeypatch.setattr(dts_module.settings, "AZURE_STORAGE_CONNECTION_STRING",
                        "BlobEndpoint=https://example.blob.core.windows.net;AccountName=x;")
    monkeypatch.setattr(dts_module.settings, "AZURE_STORAGE_CONTAINER_NAME", "docs")

    # Download via blob manager path
    class FakeMgr:
        def download_to_temp(self, blob):
            import tempfile
            fd, p = tempfile.mkstemp()
            os.close(fd)
            with open(p, "wb") as f:
                f.write(b"t")
            return p

    svc.blob_storage.get_blob_storage_manager = Mock(return_value=FakeMgr())

    translated_path, result = await svc.translate_document_for_processing("/tmp/file.pdf", detected_language="en")
    assert result.status == TranslationStatus.SUCCEEDED
    assert os.path.basename(translated_path).endswith("file.pdf")


@pytest.mark.asyncio
async def test_translate_document_upload_failure_returns_failed_and_original(monkeypatch):
    svc = _service()
    svc.config.supported_formats.append(".pdf")

    # Upload fails
    svc.blob_storage.upload_blob = Mock(return_value=False)
    monkeypatch.setattr(dts_module.settings, "AZURE_STORAGE_CONNECTION_STRING",
                        "BlobEndpoint=https://example.blob.core.windows.net;AccountName=x;")
    monkeypatch.setattr(dts_module.settings, "AZURE_STORAGE_CONTAINER_NAME", "docs")

    path, result = await svc.translate_document_for_processing("/tmp/file.pdf", detected_language="en")
    assert path == "/tmp/file.pdf"
    assert result.status == TranslationStatus.FAILED


def test_generate_managed_identity_url_parses_and_raises(monkeypatch):
    svc = _service()
    # Good
    monkeypatch.setattr(dts_module.settings, "AZURE_STORAGE_CONNECTION_STRING",
                        "BlobEndpoint=https://acc.blob.core.windows.net;X=Y")
    monkeypatch.setattr(dts_module.settings, "AZURE_STORAGE_CONTAINER_NAME", "cont")
    url = svc._generate_managed_identity_url("a/b/c.pdf")
    assert url == "https://acc.blob.core.windows.net/cont/a/b/c.pdf"

    # Bad (no BlobEndpoint)
    monkeypatch.setattr(dts_module.settings, "AZURE_STORAGE_CONNECTION_STRING", "AccountName=foo;")
    with pytest.raises(ValueError):
        svc._generate_managed_identity_url("x")
