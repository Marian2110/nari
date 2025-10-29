import os
import sys
from unittest.mock import patch

import pytest

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.infrastructure.translation.azure_document_translator import AzureDocumentTranslator, TranslationStatus


def _make_session(status: int, json_data=None, text_data=""):
    from unittest.mock import AsyncMock, Mock
    resp = Mock();
    resp.status = status;
    resp.json = AsyncMock(return_value=json_data);
    resp.text = AsyncMock(return_value=text_data)
    ctx = Mock();
    ctx.__aenter__ = AsyncMock(return_value=resp);
    ctx.__aexit__ = AsyncMock(return_value=False)
    sess = Mock();
    sess.get.return_value = ctx;
    sess.__aenter__ = AsyncMock(return_value=sess);
    sess.__aexit__ = AsyncMock(return_value=False)
    return sess


@pytest.mark.asyncio
async def test_poll_non_200_returns_failed():
    tr = AzureDocumentTranslator("k", "https://x.cognitiveservices.azure.com", "we")
    sess = _make_session(500, text_data="err")
    with patch("app.infrastructure.translation.azure_document_translator.aiohttp.ClientSession", return_value=sess):
        res = await tr._poll_translation_status("j1")
        assert res.status == TranslationStatus.FAILED


@pytest.mark.asyncio
async def test_poll_timeout_branch():
    tr = AzureDocumentTranslator("k", "https://x.cognitiveservices.azure.com", "we")
    tr.polling_timeout = 0  # force timeout
    # No GET will be performed as loop will not execute
    sess = _make_session(200, json_data={})
    with patch("app.infrastructure.translation.azure_document_translator.aiohttp.ClientSession", return_value=sess):
        res = await tr._poll_translation_status("j2")
        assert res.status == TranslationStatus.FAILED
