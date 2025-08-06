"""
Tests for chat router that actually use the database (testcontainers).
These tests verify that the chat endpoints work correctly with a real database.
"""
import json
import uuid
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.routers.chat import router as chat_router, get_rag_service, get_openai_service, get_personas_service
from app.services.openai_service import OpenAIService
from app.services.personas_service import PersonasService
from app.services.rag_service import RAGService
from app.models.database import get_db
from app.services.chat_history_service import ChatHistoryService

app = FastAPI()
app.include_router(chat_router, prefix="/api/v1")


@pytest.fixture
def override_dependencies_with_db(override_get_db):
    """Override dependencies but keep real database"""
    mock_personas_service = Mock(spec=PersonasService)
    mock_openai_service = Mock(spec=OpenAIService)
    mock_rag_service = Mock(spec=RAGService)

    app.dependency_overrides[get_personas_service] = lambda: mock_personas_service
    app.dependency_overrides[get_openai_service] = lambda: mock_openai_service
    app.dependency_overrides[get_rag_service] = lambda: mock_rag_service
    app.dependency_overrides[get_db] = override_get_db

    yield mock_personas_service, mock_openai_service, mock_rag_service

    app.dependency_overrides = {}


@pytest.mark.asyncio
async def test_chat_session_is_created_in_database(override_dependencies_with_db, test_db_session):
    """Test that chat sessions are actually created in the testcontainers database"""
    mock_personas_service, mock_openai_service, mock_rag_service = override_dependencies_with_db

    async def mock_stream_generator():
        yield "Test "
        yield "response"

    # Mock the services
    mock_personas_service.get_system_prompt.return_value = "Test prompt"
    mock_personas_service.get_model_parameters.return_value = {
        "temperature": 0.5,
        "max_tokens": 1000
    }

    mock_rag_service.enhance_prompt_with_conversation_context = AsyncMock(return_value={
        "has_context": True,
        "context": "Test context",
        "sources": [{"filename": "test.pdf", "content": "test content"}],
        "allow_conversation": True
    })
    mock_rag_service.format_conversation_prompt = Mock(return_value="Enhanced prompt")

    mock_openai_service.stream_chat_completion = AsyncMock(return_value=mock_stream_generator())

    # Make a request to the chat endpoint
    session_id = str(uuid.uuid4())
    test_request = {
        "messages": [
            {"role": "user", "content": "What is the meaning of life?"}
        ],
        "persona": "elev"
    }

    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.post(
            "/api/v1/chat",
            json=test_request,
            headers={"session_id": session_id}
        )

    assert response.status_code == 200

    # Verify that the session was created in the database
    chat_service = ChatHistoryService(test_db_session)
    session = chat_service.get_session(session_id)
    assert session is not None
    assert session.session_id == session_id
    assert session.persona == "elev"

    # Verify that messages were created in the database
    messages = chat_service.get_session_messages(session_id)
    assert len(messages) >= 2  # At least user message and assistant message

    # Find user message
    user_messages = [msg for msg in messages if msg.role == "user"]
    assert len(user_messages) == 1
    assert user_messages[0].content == "What is the meaning of life?"

    # Find assistant messages
    assistant_messages = [msg for msg in messages if msg.role == "assistant"]
    assert len(assistant_messages) >= 1


@pytest.mark.asyncio
async def test_get_sessions_from_database(override_dependencies_with_db, test_db_session):
    """Test that the get sessions endpoint actually retrieves from testcontainers database"""
    # First, create some sessions directly in the database
    chat_service = ChatHistoryService(test_db_session)
    
    session_ids = [str(uuid.uuid4()) for _ in range(3)]
    personas = ["elev", "profesor", "parinte"]
    
    for session_id, persona in zip(session_ids, personas):
        chat_service.get_or_create_session(session_id, persona)
        chat_service.add_message(session_id, "user", f"Test question for {persona}")
        chat_service.add_message(session_id, "assistant", f"Test answer for {persona}")

    # Now retrieve sessions via the API endpoint
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.get("/api/v1/chat/sessions")

    assert response.status_code == 200
    data = response.json()
    
    assert "sessions" in data
    assert len(data["sessions"]) == 3
    
    # Verify session data
    retrieved_session_ids = [s["session_id"] for s in data["sessions"]]
    retrieved_personas = [s["persona"] for s in data["sessions"]]
    
    for session_id in session_ids:
        assert session_id in retrieved_session_ids
    
    for persona in personas:
        assert persona in retrieved_personas


@pytest.mark.asyncio
async def test_get_session_messages_from_database(override_dependencies_with_db, test_db_session):
    """Test that getting session messages retrieves from testcontainers database"""
    # Create a session with messages directly in the database
    chat_service = ChatHistoryService(test_db_session)
    session_id = str(uuid.uuid4())
    persona = "profesor"
    
    chat_service.get_or_create_session(session_id, persona)
    chat_service.add_message(session_id, "user", "How does gravity work?")
    chat_service.add_message(session_id, "assistant", "Gravity is a fundamental force...")
    chat_service.add_message(session_id, "user", "Can you give an example?")
    chat_service.add_message(session_id, "assistant", "Sure! When you drop an apple...")

    # Retrieve messages via API
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.get(f"/api/v1/chat/sessions/{session_id}")

    assert response.status_code == 200
    data = response.json()
    
    assert data["session_id"] == session_id
    assert data["persona"] == persona
    assert len(data["messages"]) == 4
    
    # Check message order and content
    messages = data["messages"]
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "How does gravity work?"
    assert messages[1]["role"] == "assistant"
    assert messages[1]["content"] == "Gravity is a fundamental force..."
    assert messages[2]["role"] == "user"
    assert messages[2]["content"] == "Can you give an example?"
    assert messages[3]["role"] == "assistant"
    assert messages[3]["content"] == "Sure! When you drop an apple..."


@pytest.mark.asyncio
async def test_database_isolation_in_router_tests(test_db_session):
    """Test that router tests start with clean database"""
    # This verifies that even router tests get isolated database state
    chat_service = ChatHistoryService(test_db_session)
    sessions = chat_service.get_user_sessions(limit=100)
    
    # Should start with empty database for each test
    assert len(sessions) == 0
