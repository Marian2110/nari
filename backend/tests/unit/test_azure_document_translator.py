import os
import sys
from unittest.mock import AsyncMock, Mock, patch

import pytest

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.infrastructure.translation.azure_document_translator import AzureDocumentTranslator, DocumentTranslationResult, \
    TranslationStatus


def _make_session_post(status: int, headers: dict | None = None, json_data=None, text_data=""):
    resp = Mock()
    resp.status = status
    resp.headers = headers or {}
    resp.json = AsyncMock(return_value=json_data)
    resp.text = AsyncMock(return_value=text_data)

    ctx = Mock()
    ctx.__aenter__ = AsyncMock(return_value=resp)
    ctx.__aexit__ = AsyncMock(return_value=False)

    sess = Mock()
    sess.post.return_value = ctx
    sess.get.return_value = ctx
    sess.delete.return_value = ctx
    sess.__aenter__ = AsyncMock(return_value=sess)
    sess.__aexit__ = AsyncMock(return_value=False)
    return sess


@pytest.mark.asyncio
async def test_submit_translation_job_success_and_failure():
    tr = AzureDocumentTranslator("k", "https://x.cognitiveservices.azure.com", "we")

    # Success 202
    headers = {"Operation-Location": "https://x/translator/text/batch/v1.1/batches/job123"}
    sess = _make_session_post(202, headers=headers)
    with patch("app.infrastructure.translation.azure_document_translator.aiohttp.ClientSession", return_value=sess):
        job = await tr._submit_translation_job({})
        assert job == "job123"

    # Failure 400
    sess2 = _make_session_post(400, json_data={"error": "bad"}, text_data="bad")
    with patch("app.infrastructure.translation.azure_document_translator.aiohttp.ClientSession", return_value=sess2):
        job2 = await tr._submit_translation_job({})
        assert job2 is None


@pytest.mark.asyncio
async def test_poll_translation_status_succeeded(monkeypatch):
    tr = AzureDocumentTranslator("k", "https://x.cognitiveservices.azure.com", "we")

    data = {"status": "Succeeded",
            "summary": {"total": 1, "success": 1, "failed": 0, "inProgress": 0, "totalCharacterCharged": 10}}
    sess = _make_session_post(200, json_data=data)

    with patch("app.infrastructure.translation.azure_document_translator.aiohttp.ClientSession", return_value=sess):
        with patch("asyncio.sleep", new=AsyncMock(return_value=None)):
            result = await tr._poll_translation_status("job123")
            assert result.status == TranslationStatus.SUCCEEDED
            assert result.total_characters_charged == 10


@pytest.mark.asyncio
async def test_submit_and_poll_wrapper_sets_processing_time_and_target_lang():
    tr = AzureDocumentTranslator("k", "https://x.cognitiveservices.azure.com", "we")

    with patch.object(tr, "_submit_translation_job", AsyncMock(return_value="jobZ")):
        dummy = DocumentTranslationResult(job_id="jobZ", status=TranslationStatus.SUCCEEDED)
        with patch.object(tr, "_poll_translation_status", AsyncMock(return_value=dummy)):
            out = await tr._submit_and_poll_translation({}, target_language="ro")
            assert out.job_id == "jobZ"
            assert out.target_language == "ro"
            assert out.processing_time is not None


@pytest.mark.asyncio
async def test_get_translation_status_and_cancel_and_formats():
    tr = AzureDocumentTranslator("k", "https://x.cognitiveservices.azure.com", "we")

    # get_translation_status success
    data = {"status": "Succeeded",
            "summary": {"total": 1, "success": 1, "failed": 0, "inProgress": 0, "totalCharacterCharged": 5}}
    sess_ok = _make_session_post(200, json_data=data)
    with patch("app.infrastructure.translation.azure_document_translator.aiohttp.ClientSession", return_value=sess_ok):
        res = await tr.get_translation_status("j1")
        assert res.status == TranslationStatus.SUCCEEDED

    # cancel success
    sess_del_ok = _make_session_post(202)
    with patch("app.infrastructure.translation.azure_document_translator.aiohttp.ClientSession",
               return_value=sess_del_ok):
        ok = await tr.cancel_translation("j1")
        assert ok is True

    # formats success
    formats_data = {"value": [{"format": "pdf"}]}
    sess_fmt = _make_session_post(200, json_data=formats_data)
    with patch("app.infrastructure.translation.azure_document_translator.aiohttp.ClientSession", return_value=sess_fmt):
        fmts = await tr.get_supported_formats()
        assert fmts == [{"format": "pdf"}]
