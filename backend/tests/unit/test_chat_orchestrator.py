import asyncio
import json
import os
import sys
from typing import List
from unittest.mock import Mock, patch

import pytest
from fastapi import HTTPException

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.chat_orchestrator import ChatOrchestrator
from app.domain.entities.chat_entities import RequestBody, ChatMessage


class _Req:
    async def is_disconnected(self) -> bool:
        return False


@pytest.mark.asyncio
async def test_process_chat_message_with_sources_and_persist():
    # Mocks for dependencies
    lang = Mock()
    lang.detect_primary_language.return_value = "ro"

    trans = Mock()

    personas = Mock()
    personas.get_system_prompt.return_value = "SYSTEM(profesor)"
    personas.get_model_parameters.return_value = {"max_tokens": 64, "temperature": 0.1}

    rag = Mock()
    rag.enhance_prompt_with_context.return_value = {
        "has_context": True,
        "chunks": [{"text": "alpha"}],
        "sources": [{"filename": "doc.pdf", "content": "chunk text", "score": 0.91}],
    }
    rag.format_enhanced_prompt.return_value = "ENHANCED"

    async def agen():
        for t in ["Salut", ", lume!"]:
            await asyncio.sleep(0)
            yield t

    openai = Mock()
    openai.instance_stream_chat_completion.side_effect = lambda *a, **k: agen()

    # Patch ChatDatabaseOperations used inside orchestrator
    with patch(
        "app.application.services.chat_orchestrator.ChatDatabaseOperations"
    ) as CDB:
        # Mock ensure_session_exists and get_recent_messages
        CDB.ensure_session_exists.return_value = {
            "session_id": "sess1",
            "persona": "profesor",
        }
        CDB.get_recent_messages.return_value = [
            {"role": "user", "content": "prev"},
            {"role": "assistant", "content": "ans"},
        ]
        CDB.add_single_message.return_value = "msg_id"

        orch = ChatOrchestrator(lang, trans, openai, personas, rag)
        body = RequestBody(
            messages=[ChatMessage(role="user", content="Ce este fotosinteza?")],
            persona="profesor",
        )
        resp = await orch.process_chat_message(body, session_id="sess1", request=_Req(), db=None, include_sources=True)

        chunks: List[bytes] = []
        async for chunk in resp.body_iterator:
            chunks.append(chunk.encode("utf-8") if isinstance(chunk, str) else chunk)
        text = b"".join(chunks).decode("utf-8")

        assert '"status": "processing"' in text
        assert '"sources"' in text
        assert "Salut" in text and "done" in text


@pytest.mark.asyncio
async def test_process_chat_message_missing_persona_for_new_session_raises_400():
    lang = Mock();
    lang.detect_primary_language.return_value = "ro"
    trans = Mock();
    personas = Mock();
    rag = Mock();
    openai = Mock()

    with patch(
        "app.application.services.chat_orchestrator.ChatDatabaseOperations"
    ) as CDB:
        # Simulate missing persona error
        CDB.ensure_session_exists.side_effect = HTTPException(
            status_code=400, detail="Persona is required"
        )
        CDB.get_recent_messages.return_value = []

        orch = ChatOrchestrator(lang, trans, openai, personas, rag)
        body = RequestBody(
            messages=[ChatMessage(role="user", content="Salut")], persona=None
        )
        with pytest.raises(HTTPException) as ei:
            await orch.process_chat_message(body, session_id="new1", request=_Req(), db=None, include_sources=False)
        assert ei.value.status_code == 400
        assert "Persona is required" in ei.value.detail


@pytest.mark.asyncio
async def test_rag_failure_falls_back_and_no_sources_streamed():
    lang = Mock();
    lang.detect_primary_language.return_value = "ro"
    trans = Mock();
    personas = Mock();
    personas.get_system_prompt.return_value = "SYS(elev)";
    personas.get_model_parameters.return_value = {"max_tokens": 64, "temperature": 0.1}
    openai = Mock()

    async def agen():
        for t in ["Salut"]:
            await asyncio.sleep(0)
            yield t

    openai.instance_stream_chat_completion.side_effect = lambda *a, **k: agen()

    rag = Mock()
    rag.enhance_prompt_with_context.side_effect = Exception("rag boom")

    with patch(
        "app.application.services.chat_orchestrator.ChatDatabaseOperations"
    ) as CDB:
        # Mock session exists with persona
        CDB.ensure_session_exists.return_value = {
            "session_id": "sess1",
            "persona": "profesor",
        }
        CDB.get_recent_messages.return_value = []
        CDB.add_single_message.return_value = "msg_id"

        orch = ChatOrchestrator(lang, trans, openai, personas, rag)
        body = RequestBody(
            messages=[ChatMessage(role="user", content="Salut")], persona="elev"
        )
        resp = await orch.process_chat_message(body, session_id="sess1", request=_Req(), db=None, include_sources=True)

        chunks: List[bytes] = []
        async for chunk in resp.body_iterator:
            chunks.append(chunk.encode("utf-8") if isinstance(chunk, str) else chunk)
        out = b"".join(chunks).decode("utf-8")

        assert "processing" in out
        assert "Salut" in out
        assert out.count('"sources"') == 0


@pytest.mark.asyncio
async def test_content_filter_moderation_path_streams_moderation_and_done():
    lang = Mock();
    lang.detect_primary_language.return_value = "ro"
    trans = Mock();
    personas = Mock();
    personas.get_model_parameters.return_value = {"max_tokens": 64, "temperature": 0.1};
    rag = Mock();
    rag.enhance_prompt_with_context.return_value = {"has_context": False}

    async def agen_error():
        raise Exception("content_filter ResponsibleAIPolicyViolation 'content_filter_result': {\"category\":\"Hate\"}")
        if False:
            yield "never"

    openai = Mock()
    openai.instance_stream_chat_completion.side_effect = lambda *a, **k: agen_error()

    with patch(
        "app.application.services.chat_orchestrator.ChatDatabaseOperations"
    ) as CDB:
        # Mock session exists with persona
        CDB.ensure_session_exists.return_value = {
            "session_id": "sess1",
            "persona": "profesor",
        }
        CDB.get_recent_messages.return_value = []
        CDB.add_single_message.return_value = "msg_id"

        orch = ChatOrchestrator(lang, trans, openai, personas, rag)
        body = RequestBody(
            messages=[ChatMessage(role="user", content="Salut")], persona="elev"
        )
        resp = await orch.process_chat_message(body, session_id="sess1", request=_Req(), db=None, include_sources=False)

        lines: List[str] = []
        async for chunk in resp.body_iterator:
            s = chunk if isinstance(chunk, str) else chunk.decode("utf-8")
            lines.append(s.strip())

        payloads = [json.loads(l[len("data: "):]) for l in lines if l.startswith("data: ")]
        assert any(p.get("moderation") for p in payloads)
        assert payloads[-1].get("done") is True
