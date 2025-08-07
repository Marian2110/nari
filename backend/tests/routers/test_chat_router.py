import json
from datetime import datetime
from unittest.mock import AsyncMock, patch, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import AsyncClient

from app.routers.chat import router as chat_router, get_rag_service, get_openai_service, get_personas_service
from app.services.openai_service import OpenAIService
from app.services.personas_service import PersonasService
from app.services.rag_service import RAGService
from app.models.database import get_db

app = FastAPI()
app.include_router(chat_router, prefix="/api/v1")
client = TestClient(app)


@pytest.fixture(autouse=True)
def override_dependencies():
    mock_personas_service = Mock(spec=PersonasService)
    mock_openai_service = Mock(spec=OpenAIService)
    mock_rag_service = Mock(spec=RAGService)

    # Mock database session for tests that don't need real DB
    def mock_get_db():
        mock_db = Mock()
        # Mock basic database operations that ChatHistoryService might need
        mock_db.add = Mock()
        mock_db.commit = Mock()
        mock_db.query = Mock()
        mock_db.close = Mock()
        yield mock_db

    app.dependency_overrides[get_personas_service] = lambda: mock_personas_service
    app.dependency_overrides[get_openai_service] = lambda: mock_openai_service
    app.dependency_overrides[get_rag_service] = lambda: mock_rag_service
    app.dependency_overrides[get_db] = mock_get_db

    yield mock_personas_service, mock_openai_service, mock_rag_service

    app.dependency_overrides = {}


@pytest.mark.asyncio
async def test_process_chat_message(override_dependencies):
    mock_personas_service, mock_openai_service, mock_rag_service = override_dependencies

    async def mock_stream_generator():
        yield "Acesta "
        yield "este "
        yield "un "
        yield "răspuns "
        yield "de "
        yield "test."

    mock_personas_service.get_system_prompt.return_value = "Sistem prompt test"
    mock_personas_service.get_model_parameters.return_value = {
        "temperature": 0.5,
        "max_tokens": 1000
    }

    mock_rag_service.enhance_prompt_with_conversation_context = AsyncMock(return_value={
        "has_context": True,
        "context": "Test context",
        "sources": ["Doc1.pdf"],
        "allow_conversation": True
    })
    mock_rag_service.format_conversation_prompt = Mock(return_value="Sistem prompt test cu context")

    mock_openai_service.stream_chat_completion = AsyncMock()
    mock_openai_service.stream_chat_completion.return_value = mock_stream_generator()

    test_request = {
        "messages": [
            {"role": "user", "content": "Aceasta este o întrebare de test"}
        ],
        "persona": "elev"
    }

    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.post(
            "/api/v1/chat",
            json=test_request,
            headers={"session_id": "test_session_123"}
        )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["x-session-id"] == "test_session_123"
    assert response.headers["x-persona"] == "elev"


@pytest.mark.asyncio
async def test_chat_with_multiple_messages(override_dependencies):
    mock_personas_service, mock_openai_service, mock_rag_service = override_dependencies

    async def mock_stream_generator():
        yield "Răspuns "
        yield "pentru "
        yield "conversație "
        yield "cu multiple mesaje."

    mock_personas_service.get_system_prompt.return_value = "Sistem prompt test"
    mock_personas_service.get_model_parameters.return_value = {
        "temperature": 0.5,
        "max_tokens": 1000
    }

    mock_rag_service.enhance_prompt_with_conversation_context = AsyncMock(return_value={
        "has_context": True,
        "context": "Test context",
        "sources": ["Doc1.pdf"],
        "allow_conversation": True
    })
    mock_rag_service.format_conversation_prompt = Mock(return_value="Sistem prompt test cu context")

    mock_openai_service.stream_chat_completion = AsyncMock()
    mock_openai_service.stream_chat_completion.return_value = mock_stream_generator()

    test_request = {
        "messages": [
            {"role": "user", "content": "Prima întrebare"},
            {"role": "assistant", "content": "Primul răspuns"},
            {"role": "user", "content": "A doua întrebare"}
        ],
        "persona": "profesor"
    }

    response = client.post(
        "/api/v1/chat",
        json=test_request
    )

    assert response.status_code == 200

    assert response.headers["content-type"] == "text/event-stream; charset=utf-8"
    assert "x-session-id" in response.headers
    assert response.headers["x-persona"] == "profesor"

    mock_personas_service.get_system_prompt.assert_called_once_with("profesor")
    mock_personas_service.get_model_parameters.assert_called_once_with("profesor")

    call_args = mock_openai_service.stream_chat_completion.call_args[1]
    messages = call_args["messages"]
    assert len(messages) == 4
    assert messages[1]["content"] == "Prima întrebare"
    assert messages[2]["content"] == "Primul răspuns"
    assert messages[3]["content"] == "A doua întrebare"


@pytest.mark.asyncio
async def test_chat_error_handling(override_dependencies):
    mock_personas_service, mock_openai_service, mock_rag_service = override_dependencies
    mock_personas_service.get_system_prompt.return_value = "Sistem prompt test"
    mock_personas_service.get_model_parameters.return_value = {
        "temperature": 0.5,
        "max_tokens": 1000
    }

    mock_rag_service.enhance_prompt_with_conversation_context = AsyncMock(return_value={
        "has_context": True,
        "context": "Test context",
        "sources": ["Doc1.pdf"],
        "allow_conversation": True
    })
    mock_rag_service.format_conversation_prompt = Mock(return_value="Sistem prompt test cu context")

    mock_openai_service.stream_chat_completion = AsyncMock()
    mock_openai_service.stream_chat_completion.side_effect = Exception("Test error")

    test_request = {
        "messages": [
            {"role": "user", "content": "Întrebare care provoacă eroare"}
        ],
        "persona": "parinte"
    }

    response = client.post(
        "/api/v1/chat",
        json=test_request
    )

    assert response.status_code == 200

    mock_personas_service.get_system_prompt.assert_called_once()
    mock_personas_service.get_model_parameters.assert_called_once()
    mock_openai_service.stream_chat_completion.assert_called_once()


@pytest.mark.asyncio
async def test_chat_no_messages_returns_error():
    test_request = {
        "messages": [],
        "persona": "elev"
    }

    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.post("/api/v1/chat", json=test_request)

    assert response.status_code == 400
    assert response.json() == {"error": "No messages provided"}


@pytest.mark.asyncio
async def test_chat_rag_has_no_context(override_dependencies):
    mock_personas_service, mock_openai_service, mock_rag_service = override_dependencies
    mock_personas_service.get_system_prompt.return_value = "Prompt"
    mock_personas_service.get_model_parameters.return_value = {"temperature": 0.5, "max_tokens": 1000}

    # Mock both conversation-aware and fallback RAG methods
    mock_rag_service.enhance_prompt_with_conversation_context = AsyncMock(return_value={
        "has_context": False,
        "no_context_message": "Nu am găsit informații relevante.",
        "allow_conversation": False
    })
    
    # Also mock the fallback method in case it gets called
    mock_rag_service.enhance_prompt_with_context = AsyncMock(return_value={
        "has_context": False,
        "no_context_message": "Nu am găsit informații relevante."
    })

    test_request = {
        "messages": [{"role": "user", "content": "Ce este gravitația?"}],
        "persona": "elev"
    }

    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.post("/api/v1/chat", json=test_request)

    assert response.status_code == 200
    assert response.headers["content-type"] == "text/event-stream; charset=utf-8"
    
    # Parse streaming response
    response_text = response.text
    lines = response_text.strip().split('\n\n')
    
    messages = []
    for line in lines:
        if line.startswith('data: '):
            try:
                data = json.loads(line[6:])  # Remove 'data: ' prefix
                messages.append(data)
            except json.JSONDecodeError:
                continue
    
    # Should have 2 messages: one with the no-context text and one with done=True
    assert len(messages) == 2
    
    # First message should contain the no-context message
    assert messages[0]["text"] == "Nu am găsit informații relevante."
    
    # Second message should indicate completion with has_context=False
    assert messages[1]["text"] == ""
    assert messages[1]["done"] is True
    assert messages[1]["has_context"] is False


@pytest.mark.asyncio
async def test_chat_without_rag(override_dependencies):
    mock_personas_service, mock_openai_service, mock_rag_service = override_dependencies

    async def mock_stream_generator():
        yield "Fără "
        yield "RAG"

    mock_personas_service.get_system_prompt.return_value = "Prompt simplu"
    mock_personas_service.get_model_parameters.return_value = {"temperature": 0.7, "max_tokens": 800}

    mock_openai_service.stream_chat_completion = AsyncMock(return_value=mock_stream_generator())

    test_request = {
        "messages": [{"role": "user", "content": "Ce este fizica?"}],
        "persona": "elev"
    }

    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.post("/api/v1/chat?use_rag=false", json=test_request)

    assert response.status_code == 200
    assert response.headers["x-persona"] == "elev"


@pytest.mark.asyncio
async def test_chat_rag_error_handling(override_dependencies):
    """Test error handling when RAG service fails"""
    mock_personas_service, mock_openai_service, mock_rag_service = override_dependencies

    mock_personas_service.get_system_prompt.return_value = "Test prompt"
    mock_personas_service.get_model_parameters.return_value = {"temperature": 0.5, "max_tokens": 1000}

    # Mock both RAG service methods to raise exceptions
    mock_rag_service.enhance_prompt_with_conversation_context = AsyncMock(side_effect=Exception("Conversation RAG service failed"))
    mock_rag_service.enhance_prompt_with_context = AsyncMock(side_effect=Exception("Fallback RAG service failed"))

    test_request = {
        "messages": [{"role": "user", "content": "Test question"}],
        "persona": "elev"
    }

    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.post("/api/v1/chat", json=test_request)

    assert response.status_code == 500
    data = response.json()
    assert "A apărut o eroare în procesarea întrebării" in data["response"]
    assert "error" in data


# Session management tests
@patch('app.routers.chat.ChatHistoryService')
@pytest.mark.asyncio
async def test_get_chat_sessions(mock_chat_history_service):
    """Test getting all chat sessions"""
    # Mock the service and its methods
    mock_service_instance = Mock()
    mock_chat_history_service.return_value = mock_service_instance

    # Mock session data
    mock_session = Mock()
    mock_session.session_id = "test_session_123"
    mock_service_instance.get_user_sessions.return_value = [mock_session]

    mock_service_instance.get_session_summary.return_value = {
        "session_id": "test_session_123",
        "title": "Test Session",
        "persona": "elev",
        "created_at": "2025-08-04T10:00:00",
        "updated_at": "2025-08-04T11:00:00",
        "message_count": 5
    }

    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.get("/api/v1/chat/sessions")

    assert response.status_code == 200
    data = response.json()
    assert "sessions" in data
    assert len(data["sessions"]) == 1
    assert data["sessions"][0]["session_id"] == "test_session_123"
    assert data["sessions"][0]["title"] == "Test Session"


@patch('app.routers.chat.ChatHistoryService')
@pytest.mark.asyncio
async def test_get_session_messages(mock_chat_history_service):
    """Test getting messages for a specific session"""
    mock_service_instance = Mock()
    mock_chat_history_service.return_value = mock_service_instance

    # Mock session
    mock_session = Mock()
    mock_session.session_id = "test_session_123"
    mock_session.title = "Test Session"
    mock_session.persona = "elev"
    mock_session.created_at = datetime(2025, 8, 4, 10, 0, 0)
    mock_session.updated_at = datetime(2025, 8, 4, 11, 0, 0)

    mock_service_instance.get_session.return_value = mock_session

    # Mock messages
    mock_messages = [
        Mock(role="user", content="Hello", timestamp=datetime(2025, 8, 4, 10, 30, 0)),
        Mock(role="assistant", content="Hi there!", timestamp=datetime(2025, 8, 4, 10, 31, 0))
    ]
    mock_service_instance.get_session_messages.return_value = mock_messages
    mock_service_instance.format_messages_for_api.return_value = [
        {"role": "user", "content": "Hello", "timestamp": "2025-08-04T10:30:00"},
        {"role": "assistant", "content": "Hi there!", "timestamp": "2025-08-04T10:31:00"}
    ]

    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.get("/api/v1/chat/sessions/test_session_123")

    assert response.status_code == 200
    data = response.json()
    assert data["session_id"] == "test_session_123"
    assert data["title"] == "Test Session"
    assert data["persona"] == "elev"
    assert len(data["messages"]) == 2
    assert data["messages"][0]["content"] == "Hello"


@patch('app.routers.chat.ChatHistoryService')
@pytest.mark.asyncio
async def test_get_session_messages_not_found(mock_chat_history_service):
    """Test getting messages for non-existent session"""
    mock_service_instance = Mock()
    mock_chat_history_service.return_value = mock_service_instance
    mock_service_instance.get_session.return_value = None

    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.get("/api/v1/chat/sessions/nonexistent")

    assert response.status_code == 404
    assert response.json()["error"] == "Session not found"


@patch('app.routers.chat.ChatHistoryService')
@pytest.mark.asyncio
async def test_update_session_title(mock_chat_history_service):
    """Test updating session title"""
    mock_service_instance = Mock()
    mock_chat_history_service.return_value = mock_service_instance

    # Mock updated session
    mock_updated_session = Mock()
    mock_updated_session.session_id = "test_session_123"
    mock_updated_session.title = "New Title"
    mock_updated_session.updated_at = datetime(2025, 8, 4, 12, 0, 0)

    mock_service_instance.update_session_title.return_value = mock_updated_session

    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.put("/api/v1/chat/sessions/test_session_123/title", json={"title": "New Title"})

    assert response.status_code == 200
    data = response.json()
    assert data["session_id"] == "test_session_123"
    assert data["title"] == "New Title"
    assert "updated_at" in data


@patch('app.routers.chat.ChatHistoryService')
@pytest.mark.asyncio
async def test_update_session_title_not_found(mock_chat_history_service):
    """Test updating title for non-existent session"""
    mock_service_instance = Mock()
    mock_chat_history_service.return_value = mock_service_instance
    mock_service_instance.update_session_title.return_value = None

    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.put("/api/v1/chat/sessions/nonexistent/title", json={"title": "New Title"})

    assert response.status_code == 404
    assert response.json()["error"] == "Session not found"


@patch('app.routers.chat.ChatHistoryService')
@pytest.mark.asyncio
async def test_delete_chat_session(mock_chat_history_service):
    """Test deleting a chat session"""
    mock_service_instance = Mock()
    mock_chat_history_service.return_value = mock_service_instance
    mock_service_instance.delete_session.return_value = True

    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.delete("/api/v1/chat/sessions/test_session_123")

    assert response.status_code == 200
    assert response.json()["message"] == "Session deleted successfully"


@patch('app.routers.chat.ChatHistoryService')
@pytest.mark.asyncio
async def test_delete_chat_session_not_found(mock_chat_history_service):
    """Test deleting non-existent session"""
    mock_service_instance = Mock()
    mock_chat_history_service.return_value = mock_service_instance
    mock_service_instance.delete_session.return_value = False

    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.delete("/api/v1/chat/sessions/nonexistent")

    assert response.status_code == 404
    assert response.json()["error"] == "Session not found"


@patch('app.routers.chat.ChatHistoryService')
@pytest.mark.asyncio
async def test_get_sessions_error_handling(mock_chat_history_service):
    """Test error handling in get_chat_sessions"""
    mock_service_instance = Mock()
    mock_chat_history_service.return_value = mock_service_instance
    mock_service_instance.get_user_sessions.side_effect = Exception("Database error")

    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.get("/api/v1/chat/sessions")

    assert response.status_code == 500
    assert response.json()["error"] == "Failed to retrieve chat sessions"


@pytest.mark.asyncio
async def test_english_persona_chat(override_dependencies):
    """Test chat with English personas"""
    mock_personas_service, mock_openai_service, mock_rag_service = override_dependencies

    async def mock_stream_generator():
        yield "This "
        yield "is "
        yield "a "
        yield "test "
        yield "response."

    mock_personas_service.get_system_prompt.return_value = "You are Narada, an educational assistant..."
    mock_personas_service.get_model_parameters.return_value = {
        "temperature": 0.7,
        "max_tokens": 800
    }

    mock_rag_service.enhance_prompt_with_conversation_context = AsyncMock(return_value={
        "has_context": True,
        "context": "Test context",
        "sources": ["Doc1.pdf"],
        "allow_conversation": True
    })
    mock_rag_service.format_conversation_prompt = Mock(return_value="Enhanced prompt")

    mock_openai_service.stream_chat_completion = AsyncMock()
    mock_openai_service.stream_chat_completion.return_value = mock_stream_generator()

    test_request = {
        "messages": [
            {"role": "user", "content": "How can I improve my study habits?"}
        ],
        "persona": "student"
    }

    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.post(
            "/api/v1/chat",
            json=test_request,
            headers={"session_id": "test_english_session"}
        )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["x-session-id"] == "test_english_session"
    assert response.headers["x-persona"] == "student"
