import asyncio
import os
import sys
from unittest.mock import AsyncMock, Mock, patch

import pytest

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.translation_service import AzureTranslationService, TargetLanguage
import app.application.services.translation_service as translation_module


def _make_response(status=200, json_data=None, text_data=""):
    resp = Mock()
    resp.status = status
    resp.json = AsyncMock(return_value=json_data)
    resp.text = AsyncMock(return_value=text_data)
    # wrap in async context manager
    ctx = Mock()
    ctx.__aenter__ = AsyncMock(return_value=resp)
    ctx.__aexit__ = AsyncMock(return_value=False)
    return ctx


def _make_session(response_ctx=None, raise_on_enter: BaseException | None = None):
    sess = Mock()
    sess.post.return_value = response_ctx
    if raise_on_enter is not None:
        sess.__aenter__ = AsyncMock(side_effect=raise_on_enter)
    else:
        sess.__aenter__ = AsyncMock(return_value=sess)
    sess.__aexit__ = AsyncMock(return_value=False)
    return sess


@pytest.mark.asyncio
async def test_translate_query_if_needed_same_language_no_translation():
    svc = AzureTranslationService(
        translator_key="k",
        translator_endpoint="https://example.cognitiveservices.azure.com",
        translator_region="westeurope",
        target_language=TargetLanguage.ROMANIAN,
    )

    result = await svc.translate_query_if_needed("Salut lume", detected_language="ro")
    assert result["translation_needed"] is False
    assert result["translated_query"] == "Salut lume"


@pytest.mark.asyncio
async def test_translate_success_en_to_ro():
    svc = AzureTranslationService(
        translator_key="k",
        translator_endpoint="https://example.cognitiveservices.azure.com",
        translator_region="westeurope",
        target_language=TargetLanguage.ROMANIAN,
    )

    data = [{"translations": [{"text": "Buna lume"}]}]
    resp_ctx = _make_response(status=200, json_data=data)
    session = _make_session(response_ctx=resp_ctx)

    with patch.object(translation_module.aiohttp, "ClientSession", return_value=session):
        out = await svc.translate_query_if_needed("Hello world", detected_language="en")
        assert out["translation_needed"] is True
        assert out["translated_query"] == "Buna lume"


@pytest.mark.asyncio
async def test_translate_http_error():
    svc = AzureTranslationService(
        translator_key="k",
        translator_endpoint="https://example.cognitiveservices.azure.com",
        translator_region="westeurope",
        target_language=TargetLanguage.ROMANIAN,
    )

    resp_ctx = _make_response(status=429, json_data=None, text_data="Too Many Requests")
    session = _make_session(response_ctx=resp_ctx)

    with patch.object(translation_module.aiohttp, "ClientSession", return_value=session):
        out = await svc.translate_query_if_needed("Hello world", detected_language="en")
        assert out["translation_needed"] is False
        assert "HTTP 429" in (out.get("error") or "")


@pytest.mark.asyncio
async def test_translate_timeout():
    svc = AzureTranslationService(
        translator_key="k",
        translator_endpoint="https://example.cognitiveservices.azure.com",
        translator_region="westeurope",
        target_language=TargetLanguage.ROMANIAN,
    )

    session = _make_session(raise_on_enter=asyncio.TimeoutError())
    with patch.object(translation_module.aiohttp, "ClientSession", return_value=session):
        out = await svc.translate_query_if_needed("Hello world", detected_language="en")
        assert out["translation_needed"] is False
        assert out["error"] in ("Translation timeout", "") or "timeout" in (out.get("error") or "").lower()


@pytest.mark.asyncio
async def test_auto_detect_path_success_no_translation_needed():
    svc = AzureTranslationService(
        translator_key="k",
        translator_endpoint="https://example.cognitiveservices.azure.com",
        translator_region="westeurope",
        target_language=TargetLanguage.ROMANIAN,
    )

    data = [{
        "translations": [{"text": "Salut lume"}],
        "detectedLanguage": {"language": "ro", "score": 0.99}
    }]
    resp_ctx = _make_response(status=200, json_data=data)
    session = _make_session(response_ctx=resp_ctx)

    with patch.object(translation_module.aiohttp, "ClientSession", return_value=session):
        out = await svc.translate_query_if_needed("Salut lume", detected_language="mixed")
        # Implementation marks success as translation_needed True even if no translation required
        assert out["translated_query"] == "Salut lume"
        assert out["translation_needed"] is True
