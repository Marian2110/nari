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

    def failing_get_sessions(limit):
        raise RuntimeError("boom")

    # Mock the function from the chat_database_operations module
    from app.application.services import chat_database_operations

    monkeypatch.setattr(
        chat_database_operations, "get_user_sessions_quick", failing_get_sessions
    )
    r = client.get("/api/v2/chat/sessions")
    assert r.status_code == 500


def test_get_session_messages_internal_error(client, monkeypatch):
    from datetime import datetime

    def mock_session_info(session_id):
        return {
            "session_id": session_id,
            "persona": "elev",
            "title": "t",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }

    def failing_get_messages(session_id, limit):
        raise RuntimeError("err")

    monkeypatch.setattr(chat_module, "get_session_info_quick", mock_session_info)
    monkeypatch.setattr(
        chat_module.ChatDatabaseOperations, "get_recent_messages", failing_get_messages
    )
    r = client.get("/api/v2/chat/sessions/abc")
    assert r.status_code == 500


def test_update_and_delete_internal_error(client, monkeypatch):

    def mock_session_info(session_id):
        return {
            "session_id": session_id,
            "title": "Test",
            "persona": "elev",
            "created_at": "2025-01-01T00:00:00",
        }

    def failing_update_title(session_id, title):
        raise RuntimeError("boom3")

    def failing_delete(session_id):
        raise RuntimeError("boom4")

    monkeypatch.setattr(chat_module, "get_session_info_quick", mock_session_info)
    monkeypatch.setattr(
        chat_module.ChatDatabaseOperations, "update_session_title", failing_update_title
    )
    monkeypatch.setattr(chat_module, "delete_session", failing_delete)

    r = client.put("/api/v2/chat/sessions/exists/title", json={"title": "New Title"})
    assert r.status_code == 500

    r2 = client.delete("/api/v2/chat/sessions/exists")
    assert r2.status_code == 500
