import os
import sys
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import main
from app.api.endpoints import chat as chat_module


@pytest.fixture
def client():
    return TestClient(main.app)


def test_get_chat_sessions_internal_error(client, monkeypatch):
    class Svc:
        def __init__(self, db):
            pass

        def get_user_sessions(self, limit):
            raise RuntimeError("boom")

    monkeypatch.setattr(chat_module, "ChatHistoryService", Svc)
    r = client.get("/api/v2/chat/sessions")
    assert r.status_code == 500


def test_get_session_messages_internal_error(client, monkeypatch):
    class Svc:
        def __init__(self, db):
            pass

        def get_session(self, sid):
            return Mock(session_id=sid, persona="elev", title="t", created_at=__import__('datetime').datetime.utcnow(),
                        updated_at=__import__('datetime').datetime.utcnow())

        def get_session_messages(self, sid):
            raise RuntimeError("err")

        def format_messages_for_api(self, msgs, include_sources=False):
            return []

    monkeypatch.setattr(chat_module, "ChatHistoryService", Svc)
    r = client.get("/api/v2/chat/sessions/abc")
    assert r.status_code == 500


def test_update_and_delete_internal_error(client, monkeypatch):
    class Svc:
        def __init__(self, db):
            pass

        def update_session_title(self, sid, title):
            raise RuntimeError("e")

        def delete_session(self, sid):
            raise RuntimeError("e")

    monkeypatch.setattr(chat_module, "ChatHistoryService", Svc)
    r1 = client.put("/api/v2/chat/sessions/x/title", json={"title": "t"})
    r2 = client.delete("/api/v2/chat/sessions/x")
    assert r1.status_code == 500
    assert r2.status_code == 500
