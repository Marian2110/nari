"""
Integration tests for database operations using testcontainers.
These tests verify that the database layer works correctly with real PostgreSQL containers.
"""
import uuid

import pytest

from app.models.database import ChatSession, ChatMessage
from app.services.chat_history_service import ChatHistoryService


@pytest.mark.asyncio
async def test_database_session_creation(test_db_session):
    """Test that we can create and retrieve a chat session"""
    session_id = str(uuid.uuid4())
    persona = "elev"

    # Create a session directly using the database model
    session = ChatSession(
        session_id=session_id,
        persona=persona,
        title="Test Session"
    )

    test_db_session.add(session)
    test_db_session.commit()

    # Retrieve the session
    retrieved_session = test_db_session.query(ChatSession).filter(
        ChatSession.session_id == session_id
    ).first()

    assert retrieved_session is not None
    assert retrieved_session.session_id == session_id
    assert retrieved_session.persona == persona
    assert retrieved_session.title == "Test Session"
    assert retrieved_session.is_active is True


@pytest.mark.asyncio
async def test_database_message_creation(test_db_session):
    """Test that we can create and retrieve chat messages"""
    session_id = str(uuid.uuid4())
    message_id = str(uuid.uuid4())

    # First create a session
    session = ChatSession(
        session_id=session_id,
        persona="profesor",
        title="Test Session"
    )
    test_db_session.add(session)
    test_db_session.commit()

    # Then create a message
    message = ChatMessage(
        id=message_id,
        session_id=session_id,
        role="user",
        content="Test message content"
    )
    test_db_session.add(message)
    test_db_session.commit()

    # Retrieve the message
    retrieved_message = test_db_session.query(ChatMessage).filter(
        ChatMessage.id == message_id
    ).first()

    assert retrieved_message is not None
    assert retrieved_message.id == message_id
    assert retrieved_message.session_id == session_id
    assert retrieved_message.role == "user"
    assert retrieved_message.content == "Test message content"
    assert retrieved_message.session.persona == "profesor"


@pytest.mark.asyncio
async def test_chat_history_service_integration(test_db_session):
    """Test the ChatHistoryService with real database operations"""
    chat_service = ChatHistoryService(test_db_session)

    session_id = str(uuid.uuid4())
    persona = "parinte"

    # Test session creation
    session = chat_service.get_or_create_session(session_id, persona)
    assert session.session_id == session_id
    assert session.persona == persona

    # Test adding messages
    user_message = "What is physics?"
    chat_service.add_message(session_id, "user", user_message)

    assistant_message = "Physics is the study of matter and energy."
    sources = [{"filename": "physics_book.pdf", "content": "Basic physics concepts..."}]
    chat_service.add_message(session_id, "assistant", assistant_message, sources)

    # Test retrieving messages
    messages = chat_service.get_session_messages(session_id)
    assert len(messages) == 2

    user_msg = messages[0]
    assistant_msg = messages[1]

    assert user_msg.role == "user"
    assert user_msg.content == user_message

    assert assistant_msg.role == "assistant"
    assert assistant_msg.content == assistant_message
    assert assistant_msg.sources is not None

    # Test session summary
    summary = chat_service.get_session_summary(session_id)
    assert summary is not None
    assert summary["session_id"] == session_id
    assert summary["persona"] == persona
    assert summary["message_count"] == 2


@pytest.mark.asyncio
async def test_database_isolation_between_tests(test_db_session):
    """Test that tests are properly isolated (previous test data should not exist)"""
    # This test verifies that the database is clean between tests
    sessions = test_db_session.query(ChatSession).all()
    messages = test_db_session.query(ChatMessage).all()

    # Since each test gets a fresh transaction that's rolled back,
    # we should start with empty tables
    assert len(sessions) == 0
    assert len(messages) == 0


@pytest.mark.asyncio
async def test_multiple_sessions_and_messages(test_db_session):
    """Test handling multiple sessions and messages"""
    chat_service = ChatHistoryService(test_db_session)

    # Create multiple sessions
    session_ids = [str(uuid.uuid4()) for _ in range(3)]
    personas = ["elev", "profesor", "parinte"]

    for session_id, persona in zip(session_ids, personas):
        # Create session
        chat_service.get_or_create_session(session_id, persona)

        # Add multiple messages to each session
        chat_service.add_message(session_id, "user", f"Question for {persona}")
        chat_service.add_message(session_id, "assistant", f"Answer from {persona} perspective")

    # Verify all sessions exist
    user_sessions = chat_service.get_user_sessions(limit=10)
    assert len(user_sessions) == 3

    # Verify each session has the correct messages
    for session_id, persona in zip(session_ids, personas):
        messages = chat_service.get_session_messages(session_id)
        assert len(messages) == 2
        assert messages[0].content == f"Question for {persona}"
        assert messages[1].content == f"Answer from {persona} perspective"
