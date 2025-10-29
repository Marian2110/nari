"""
Tests for ChatHistoryService database operations
"""
import json
import os
import sys
from datetime import datetime, timezone
from unittest.mock import Mock, patch

import pytest

# Ensure backend root on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.infrastructure.database.chat_history_service import ChatHistoryService
from app.domain.entities.database import ChatSession, ChatMessage


@pytest.fixture
def mock_db():
    """Fixture providing mocked database session"""
    return Mock()


@pytest.fixture
def chat_history_service(mock_db):
    """Fixture providing ChatHistoryService with mocked db"""
    return ChatHistoryService(db=mock_db)


def test_create_session(chat_history_service, mock_db):
    """Test creating a new chat session"""
    session_id = "test-session-123"
    persona = "student"
    title = "Test Session"

    # Mock the created session
    mock_session = ChatSession(session_id=session_id, persona=persona, title=title)
    mock_db.refresh = Mock(side_effect=lambda obj: setattr(obj, 'id', 1))

    result = chat_history_service.create_session(session_id, persona, title)

    mock_db.add.assert_called_once()
    mock_db.commit.assert_called_once()
    assert result.session_id == session_id
    assert result.persona == persona
    assert result.title == title


def test_create_session_default_title(chat_history_service, mock_db):
    """Test creating session with default title"""
    session_id = "test-session-456"
    persona = "teacher"

    result = chat_history_service.create_session(session_id, persona, title=None)

    assert result.title == "Nova conversație"


def test_get_session(chat_history_service, mock_db):
    """Test getting session by ID"""
    session_id = "test-session-789"
    mock_session = ChatSession(session_id=session_id, persona="student", title="Test")

    mock_query = Mock()
    mock_query.filter.return_value.first.return_value = mock_session
    mock_db.query.return_value = mock_query

    result = chat_history_service.get_session(session_id)

    assert result == mock_session
    mock_db.query.assert_called_once_with(ChatSession)


def test_get_session_not_found(chat_history_service, mock_db):
    """Test getting non-existent session"""
    mock_query = Mock()
    mock_query.filter.return_value.first.return_value = None
    mock_db.query.return_value = mock_query

    result = chat_history_service.get_session("nonexistent")

    assert result is None


def test_get_or_create_session_existing(chat_history_service, mock_db):
    """Test get_or_create when session exists"""
    session_id = "existing-session"
    existing_session = ChatSession(session_id=session_id, persona="student", title="Existing")

    with patch.object(chat_history_service, 'get_session', return_value=existing_session):
        result = chat_history_service.get_or_create_session(session_id, "student")
        assert result == existing_session


def test_get_or_create_session_new(chat_history_service, mock_db):
    """Test get_or_create when session doesn't exist"""
    session_id = "new-session"
    new_session = ChatSession(session_id=session_id, persona="student", title="Nova conversație")

    with patch.object(chat_history_service, 'get_session', return_value=None):
        with patch.object(chat_history_service, 'create_session', return_value=new_session):
            result = chat_history_service.get_or_create_session(session_id, "student")
            assert result == new_session


def test_update_session_title(chat_history_service, mock_db):
    """Test updating session title"""
    session_id = "update-session"
    mock_session = ChatSession(session_id=session_id, persona="student", title="Old Title")

    with patch.object(chat_history_service, 'get_session', return_value=mock_session):
        result = chat_history_service.update_session_title(session_id, "New Title")

        assert result.title == "New Title"
        mock_db.commit.assert_called_once()
        mock_db.refresh.assert_called_once()


def test_update_session_title_not_found(chat_history_service, mock_db):
    """Test updating title of non-existent session"""
    with patch.object(chat_history_service, 'get_session', return_value=None):
        result = chat_history_service.update_session_title("nonexistent", "Title")
        assert result is None


def test_add_message(chat_history_service, mock_db):
    """Test adding message to session"""
    session_id = "message-session"
    role = "user"
    content = "Hello, this is a test message"
    sources = [{"title": "Doc1", "page": 1}]

    mock_session = ChatSession(session_id=session_id, persona="student", title="Nova conversație")

    with patch.object(chat_history_service, 'get_session', return_value=mock_session):
        result = chat_history_service.add_message(session_id, role, content, sources)

        assert result.session_id == session_id
        assert result.role == role
        assert result.content == content
        assert result.sources == json.dumps(sources)
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()


def test_add_message_auto_title_generation(chat_history_service, mock_db):
    """Test auto-generating title from first user message"""
    session_id = "autotitle-session"
    role = "user"
    content = "This is a very long message that should be truncated to 50 characters for the title"

    mock_session = ChatSession(session_id=session_id, persona="student", title="Nova conversație")

    with patch.object(chat_history_service, 'get_session', return_value=mock_session):
        chat_history_service.add_message(session_id, role, content)

        # Title should be first 50 chars + "..."
        assert mock_session.title == content[:50] + "..."


def test_add_message_no_auto_title_for_assistant(chat_history_service, mock_db):
    """Test that assistant messages don't auto-generate title"""
    session_id = "no-autotitle-session"
    role = "assistant"
    content = "Response message"

    mock_session = ChatSession(session_id=session_id, persona="student", title="Nova conversație")

    with patch.object(chat_history_service, 'get_session', return_value=mock_session):
        chat_history_service.add_message(session_id, role, content)

        # Title should remain default
        assert mock_session.title == "Nova conversație"


def test_get_session_messages(chat_history_service, mock_db):
    """Test getting all messages for a session"""
    session_id = "messages-session"
    mock_messages = [
        ChatMessage(id="1", session_id=session_id, role="user", content="Hi"),
        ChatMessage(id="2", session_id=session_id, role="assistant", content="Hello"),
    ]

    mock_query = Mock()
    mock_query.filter.return_value.order_by.return_value.all.return_value = mock_messages
    mock_db.query.return_value = mock_query

    result = chat_history_service.get_session_messages(session_id)

    assert len(result) == 2
    assert result[0].role == "user"
    assert result[1].role == "assistant"


def test_get_user_sessions(chat_history_service, mock_db):
    """Test getting user sessions list"""
    mock_sessions = [
        ChatSession(session_id="s1", persona="student", title="Session 1"),
        ChatSession(session_id="s2", persona="teacher", title="Session 2"),
    ]

    mock_query = Mock()
    mock_query.filter.return_value.order_by.return_value.limit.return_value.all.return_value = mock_sessions
    mock_db.query.return_value = mock_query

    result = chat_history_service.get_user_sessions(limit=50)

    assert len(result) == 2
    mock_query.filter.return_value.order_by.return_value.limit.assert_called_once_with(50)


def test_delete_session(chat_history_service, mock_db):
    """Test soft deleting a session"""
    session_id = "delete-session"
    mock_session = ChatSession(session_id=session_id, persona="student", title="To Delete", is_active=True)

    with patch.object(chat_history_service, 'get_session', return_value=mock_session):
        result = chat_history_service.delete_session(session_id)

        assert result is True
        assert mock_session.is_active is False
        mock_db.commit.assert_called_once()


def test_delete_session_not_found(chat_history_service, mock_db):
    """Test deleting non-existent session"""
    with patch.object(chat_history_service, 'get_session', return_value=None):
        result = chat_history_service.delete_session("nonexistent")
        assert result is False


def test_get_session_summary(chat_history_service, mock_db):
    """Test getting session summary with message count"""
    session_id = "summary-session"
    mock_session = ChatSession(
        session_id=session_id,
        persona="student",
        title="Summary Test",
        is_active=True,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )

    mock_count_query = Mock()
    mock_count_query.filter.return_value.count.return_value = 5

    with patch.object(chat_history_service, 'get_session', return_value=mock_session):
        with patch.object(mock_db, 'query', return_value=mock_count_query):
            result = chat_history_service.get_session_summary(session_id)

            assert result is not None
            assert result["session_id"] == session_id
            assert result["message_count"] == 5
            assert result["persona"] == "student"


def test_get_session_summary_inactive(chat_history_service, mock_db):
    """Test getting summary for inactive session returns None"""
    session_id = "inactive-session"
    mock_session = ChatSession(session_id=session_id, persona="student", title="Inactive", is_active=False)

    with patch.object(chat_history_service, 'get_session', return_value=mock_session):
        result = chat_history_service.get_session_summary(session_id)
        assert result is None


def test_format_messages_for_api_with_sources(chat_history_service):
    """Test formatting messages with sources"""
    messages = [
        ChatMessage(
            id="1",
            session_id="s1",
            role="user",
            content="Question",
            sources=None,
            created_at=datetime.now(timezone.utc)
        ),
        ChatMessage(
            id="2",
            session_id="s1",
            role="assistant",
            content="Answer",
            sources=json.dumps([{"title": "Doc1", "page": 2}]),
            created_at=datetime.now(timezone.utc)
        ),
    ]

    result = chat_history_service.format_messages_for_api(messages, include_sources=True)

    assert len(result) == 2
    assert result[0]["role"] == "user"
    assert "sources" not in result[0]
    assert result[1]["role"] == "assistant"
    assert "sources" in result[1]
    assert result[1]["sources"] == [{"title": "Doc1", "page": 2}]


def test_format_messages_for_api_without_sources(chat_history_service):
    """Test formatting messages without sources"""
    messages = [
        ChatMessage(
            id="1",
            session_id="s1",
            role="assistant",
            content="Answer",
            sources=json.dumps([{"title": "Doc1"}]),
            created_at=datetime.now(timezone.utc)
        ),
    ]

    result = chat_history_service.format_messages_for_api(messages, include_sources=False)

    assert len(result) == 1
    assert "sources" not in result[0]


def test_format_messages_for_api_invalid_json(chat_history_service):
    """Test formatting messages with invalid JSON sources"""
    messages = [
        ChatMessage(
            id="1",
            session_id="s1",
            role="assistant",
            content="Answer",
            sources="invalid-json",
            created_at=datetime.now(timezone.utc)
        ),
    ]

    result = chat_history_service.format_messages_for_api(messages, include_sources=True)

    # Should handle gracefully, no sources key added
    assert len(result) == 1
    assert "sources" not in result[0]
