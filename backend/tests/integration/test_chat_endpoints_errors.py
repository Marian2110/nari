import os
import sys

import pytest
from fastapi.testclient import TestClient

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import main
from app.api.endpoints import chat as chat_module


class FakeChatHistoryService404:
    def __init__(self, db):
        pass

    def get_session(self, session_id: str):
        return None

    def update_session_title(self, session_id: str, title: str):
        return None

    def delete_session(self, session_id: str) -> bool:
        return False


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(chat_module, "ChatHistoryService", FakeChatHistoryService404)
    return TestClient(main.app)


def test_get_session_messages_404(client):
    r = client.get("/api/v2/chat/sessions/does-not-exist")
    assert r.status_code == 404
    assert r.json()["detail"] == "Session not found"


def test_update_session_title_404(client):
    r = client.put("/api/v2/chat/sessions/does-not-exist/title", json={"title": "New Title"})
    assert r.status_code == 404
    assert r.json()["detail"] == "Session not found"


def test_delete_session_404(client):
    r = client.delete("/api/v2/chat/sessions/does-not-exist")
    assert r.status_code == 404
    assert r.json()["detail"] == "Session not found"
