import pytest
import uuid
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from app.models.database import ChatSession, ChatMessage, Base
from app.services.chat_history_service import ChatHistoryService

# Use in-memory SQLite database for testing
TEST_DATABASE_URL = "sqlite:///:memory:"
test_engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

@pytest.fixture(scope="function")
def db_session():
    # Create tables for each test
    Base.metadata.create_all(bind=test_engine)
    session = TestSessionLocal()
    
    try:
        yield session
    finally:
        session.close()
        # Drop all tables after test
        Base.metadata.drop_all(bind=test_engine)

@pytest.fixture
def chat_history_service(db_session: Session):
    return ChatHistoryService(db=db_session)

@pytest.fixture
def unique_session_id():
    """Generate unique session ID for each test"""
    return f"test_session_{uuid.uuid4().hex[:8]}"

def test_create_session(chat_history_service: ChatHistoryService):
    session = chat_history_service.create_session("test_session", "persona1")
    assert session.session_id == "test_session"
    assert session.persona == "persona1"
    assert session.title == "Nova conversație"

def test_get_session(chat_history_service: ChatHistoryService):
    chat_history_service.create_session("test_session", "persona1")
    session = chat_history_service.get_session("test_session")
    assert session is not None
    assert session.session_id == "test_session"

def test_add_message(chat_history_service: ChatHistoryService):
    chat_history_service.create_session("test_session", "persona1")
    message = chat_history_service.add_message("test_session", "user", "Hello, world!")
    assert message.session_id == "test_session"
    assert message.role == "user"
    assert message.content == "Hello, world!"

def test_get_session_messages(chat_history_service: ChatHistoryService):
    chat_history_service.create_session("test_session", "persona1")
    chat_history_service.add_message("test_session", "user", "Hello, world!")
    messages = chat_history_service.get_session_messages("test_session")
    assert len(messages) == 1
    assert messages[0].content == "Hello, world!"

def test_update_session_title(chat_history_service: ChatHistoryService):
    chat_history_service.create_session("test_session", "persona1")
    chat_history_service.update_session_title("test_session", "New Title")
    session = chat_history_service.get_session("test_session")
    assert session.title == "New Title"

def test_delete_session(chat_history_service: ChatHistoryService):
    chat_history_service.create_session("test_session", "persona1")
    result = chat_history_service.delete_session("test_session")
    assert result is True
    session = chat_history_service.get_session("test_session")
    assert session.is_active is False

def test_title_generation_on_first_message(chat_history_service: ChatHistoryService):
    chat_history_service.create_session("test_session", "persona1")
    chat_history_service.add_message("test_session", "user", "Hello Chatbot")
    session = chat_history_service.get_session("test_session")
    assert session.title == "Hello Chatbot"

def test_title_truncation_for_long_messages(chat_history_service: ChatHistoryService):
    """Test that titles are truncated for messages longer than 50 characters"""
    chat_history_service.create_session("test_session", "persona1")
    long_message = "This is a very long message that should be truncated because it exceeds the fifty character limit"
    chat_history_service.add_message("test_session", "user", long_message)
    session = chat_history_service.get_session("test_session")
    assert len(session.title) == 53  # 50 chars + "..."
    assert session.title.endswith("...")

def test_get_or_create_session_existing(chat_history_service: ChatHistoryService):
    """Test get_or_create_session with existing session"""
    original_session = chat_history_service.create_session("test_session", "persona1")
    retrieved_session = chat_history_service.get_or_create_session("test_session", "persona1")
    assert original_session.session_id == retrieved_session.session_id
    assert original_session.created_at == retrieved_session.created_at

def test_get_or_create_session_new(chat_history_service: ChatHistoryService):
    """Test get_or_create_session with new session"""
    session = chat_history_service.get_or_create_session("new_session", "persona2")
    assert session.session_id == "new_session"
    assert session.persona == "persona2"
    assert session.title == "Nova conversație"

def test_add_message_with_sources(chat_history_service: ChatHistoryService):
    """Test adding a message with sources"""
    chat_history_service.create_session("test_session", "persona1")
    sources = [{"filename": "doc1.pdf", "content": "Some content from document"}]
    message = chat_history_service.add_message("test_session", "assistant", "Response with sources", sources)
    assert message.sources is not None
    assert "doc1.pdf" in message.sources

def test_get_session_summary(chat_history_service: ChatHistoryService):
    """Test getting session summary with message count"""
    chat_history_service.create_session("test_session", "persona1")
    chat_history_service.add_message("test_session", "user", "Hello")
    chat_history_service.add_message("test_session", "assistant", "Hi there!")
    
    summary = chat_history_service.get_session_summary("test_session")
    assert summary is not None
    assert summary["session_id"] == "test_session"
    assert summary["message_count"] == 2
    assert summary["persona"] == "persona1"

def test_get_session_summary_nonexistent(chat_history_service: ChatHistoryService):
    """Test getting summary for non-existent session"""
    summary = chat_history_service.get_session_summary("nonexistent_session")
    assert summary is None

def test_format_messages_for_api(chat_history_service: ChatHistoryService):
    """Test formatting messages for API response"""
    chat_history_service.create_session("test_session", "persona1")
    chat_history_service.add_message("test_session", "user", "Hello")
    sources = [{"filename": "doc1.pdf", "content": "Some content"}]
    chat_history_service.add_message("test_session", "assistant", "Hi!", sources)
    
    messages = chat_history_service.get_session_messages("test_session")
    formatted = chat_history_service.format_messages_for_api(messages)
    
    assert len(formatted) == 2
    assert formatted[0]["role"] == "user"
    assert formatted[0]["content"] == "Hello"
    assert "sources" not in formatted[0]  # No sources for user message
    
    assert formatted[1]["role"] == "assistant"
    assert formatted[1]["content"] == "Hi!"
    assert "sources" in formatted[1]  # Sources should be present
    assert formatted[1]["sources"][0]["filename"] == "doc1.pdf"

def test_get_user_sessions(chat_history_service: ChatHistoryService):
    """Test getting user sessions ordered by last update"""
    # Create multiple sessions
    chat_history_service.create_session("session1", "persona1")
    chat_history_service.create_session("session2", "persona2")
    chat_history_service.create_session("session3", "persona1")
    
    # Add a message to session2 to update its timestamp
    chat_history_service.add_message("session2", "user", "Hello")
    
    sessions = chat_history_service.get_user_sessions(limit=10)
    assert len(sessions) == 3
    # session2 should be first due to recent message
    assert sessions[0].session_id == "session2"

def test_delete_nonexistent_session(chat_history_service: ChatHistoryService):
    """Test deleting a session that doesn't exist"""
    result = chat_history_service.delete_session("nonexistent_session")
    assert result is False

def test_update_nonexistent_session_title(chat_history_service: ChatHistoryService):
    """Test updating title of non-existent session"""
    result = chat_history_service.update_session_title("nonexistent_session", "New Title")
    assert result is None
