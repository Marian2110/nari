import json
import os
import sys

import pytest
from fastapi.testclient import TestClient

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import main
from app.core.dependencies import get_chat_orchestrator


class FakeChatOrchestrator:
    async def process_chat_message(self, request_body, session_id: str, request, db, include_sources: bool = False):
        from fastapi.responses import StreamingResponse

        async def gen():
            yield f"data: {json.dumps({'status': 'processing'})}\n\n"
            yield f"data: {json.dumps({'text': 'hello'})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"

        return StreamingResponse(gen(), media_type="text/event-stream")


@pytest.fixture(autouse=True)
def override_chat_orchestrator():
    # Override DI for chat orchestrator at the FastAPI app level
    main.app.dependency_overrides[get_chat_orchestrator] = lambda: FakeChatOrchestrator()
    yield
    main.app.dependency_overrides.pop(get_chat_orchestrator, None)


def test_chat_streaming_endpoint_succeeds():
    client = TestClient(main.app)
    payload = {
        "messages": [{"role": "user", "content": "test"}],
        "persona": "profesor",
    }
    with client.stream("POST", "/api/v2/chat", json=payload, headers={"X-Session-ID": "it-1"}) as r:
        assert r.status_code == 200
        data = b"".join([chunk for chunk in r.iter_bytes()])
        assert b"processing" in data and b"hello" in data
