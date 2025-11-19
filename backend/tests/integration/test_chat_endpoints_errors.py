import os
import sys

import pytest
from fastapi.testclient import TestClient

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import main
from app.api.endpoints import chat as chat_module




@pytest.fixture
def client(monkeypatch):
    # Mock ChatDatabaseOperations methods
    monkeypatch.setattr(chat_module, "get_session_info_quick", lambda session_id: None)
    monkeypatch.setattr(chat_module, "delete_session", lambda session_id: False)
    monkeypatch.setattr(chat_module.ChatDatabaseOperations, "update_session_title", lambda session_id, title: False)
    monkeypatch.setattr(chat_module.ChatDatabaseOperations, "get_recent_messages", lambda session_id, limit, include_sources=True: [])
    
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
