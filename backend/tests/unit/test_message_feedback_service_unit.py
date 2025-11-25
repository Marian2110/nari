"""
Tests for MessageFeedbackService database operations
"""


from datetime import datetime, timezone
from unittest.mock import Mock, patch

import pytest

# Ensure backend root on path


from app.infrastructure.database.message_feedback_service import MessageFeedbackService
from app.domain.entities.database import MessageFeedback, ChatMessage, ChatSession, FeedbackType, IssueCategory


@pytest.fixture
def mock_db():
    """Fixture providing mocked database session"""
    return Mock()


@pytest.fixture
def message_feedback_service(mock_db):
    """Fixture providing MessageFeedbackService with mocked db"""
    return MessageFeedbackService(db=mock_db)


@pytest.fixture
def sample_chat_message():
    """Fixture providing a sample ChatMessage for testing"""
    return ChatMessage(
        id="msg-123",
        session_id="session-456",
        role="assistant",
        content="Sample assistant response",
        created_at=datetime(2023, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    )


@pytest.fixture
def sample_feedback():
    """Fixture providing sample MessageFeedback for testing"""
    return MessageFeedback(
        id="feedback-789",
        message_id="msg-123",
        feedback_type=FeedbackType.THUMBS_UP,
        issue_category=None,
        comment="Great response!",
        created_at=datetime(2023, 1, 1, 12, 0, 0, tzinfo=timezone.utc)

    )


def test_create_feedback_positive(message_feedback_service, mock_db, sample_chat_message):
    """Test creating positive feedback"""
    message_id = "msg-123"
    feedback_type_str = "thumbs_up"
    comment = "Very helpful response!"

    # Mock the message lookup
    mock_query = Mock()
    mock_query.filter.return_value.first.return_value = sample_chat_message
    mock_db.query.return_value = mock_query

    # Mock the refresh to simulate database ID assignment
    def mock_set_id(obj):
        obj.id = 'feedback-new-123'
    mock_db.refresh = Mock(side_effect=mock_set_id)

    result = message_feedback_service.create_feedback(message_id, feedback_type_str, comment=comment)

    # Verify database operations
    mock_db.add.assert_called_once()
    mock_db.commit.assert_called_once()
    mock_db.refresh.assert_called_once()
    
    assert result.message_id == message_id
    assert result.feedback_type == FeedbackType.THUMBS_UP
    assert result.issue_category is None
    assert result.comment == comment


def test_create_feedback_negative_with_issue(message_feedback_service, mock_db, sample_chat_message):
    """Test creating negative feedback with issue category"""
    message_id = "msg-123"
    feedback_type_str = "thumbs_down"
    issue_category_str = "accuracy"
    comment = "The information provided was wrong"

    # Mock the message lookup
    mock_query = Mock()
    mock_query.filter.return_value.first.return_value = sample_chat_message
    mock_db.query.return_value = mock_query

    result = message_feedback_service.create_feedback(
        message_id, 
        feedback_type_str, 
        comment=comment,
        issue_category=issue_category_str
    )

    # Verify enum conversion
    assert result.feedback_type == FeedbackType.THUMBS_DOWN
    assert result.issue_category == IssueCategory.ACCURACY
    assert result.comment == comment


def test_create_feedback_message_not_found(message_feedback_service, mock_db):
    """Test creating feedback for non-existent message raises exception"""
    message_id = "nonexistent-msg"
    
    # Mock empty query result
    mock_query = Mock()
    mock_query.filter.return_value.first.return_value = None
    mock_db.query.return_value = mock_query

    with pytest.raises(ValueError, match="Message with ID nonexistent-msg not found"):
        message_feedback_service.create_feedback(message_id, "thumbs_up")


# Removed redundant enum validation tests - covered in test_string_to_enum_conversion


def test_get_feedback_found(message_feedback_service, mock_db, sample_feedback):
    """Test getting feedback by ID when it exists"""
    feedback_id = "feedback-789"
    
    # Mock the query with chained filters
    mock_query = Mock()
    mock_query.filter.return_value.filter.return_value.first.return_value = sample_feedback
    mock_db.query.return_value = mock_query

    result = message_feedback_service.get_feedback(feedback_id)

    assert result == sample_feedback
    mock_db.query.assert_called_once_with(MessageFeedback)


# Consolidated into test_not_found_scenarios below


def test_get_message_feedback(message_feedback_service, mock_db):
    """Test getting all feedback for a specific message"""
    message_id = "msg-123"
    mock_feedback_list = [
        MessageFeedback(id="f1", message_id=message_id, feedback_type=FeedbackType.THUMBS_UP),
        MessageFeedback(id="f2", message_id=message_id, feedback_type=FeedbackType.THUMBS_DOWN)
    ]
    
    # Mock the query with full filter chain: filter -> filter -> order_by -> all
    mock_query = Mock()
    mock_query.filter.return_value.filter.return_value.order_by.return_value.all.return_value = mock_feedback_list
    mock_db.query.return_value = mock_query

    result = message_feedback_service.get_message_feedback(message_id)

    assert len(result) == 2
    assert all(feedback.message_id == message_id for feedback in result)
    mock_db.query.assert_called_once_with(MessageFeedback)


def test_get_session_feedback(message_feedback_service, mock_db):
    """Test getting all feedback for messages in a session"""
    session_id = "session-456"
    mock_feedback_list = [
        MessageFeedback(id="f1", message_id="msg-1", feedback_type=FeedbackType.THUMBS_UP),
        MessageFeedback(id="f2", message_id="msg-2", feedback_type=FeedbackType.THUMBS_DOWN)
    ]
    
    # Mock the JOIN query with single filter (removed ChatMessage.is_active filter)
    mock_query = Mock()
    mock_query.join.return_value.filter.return_value.order_by.return_value.all.return_value = mock_feedback_list
    mock_db.query.return_value = mock_query

    result = message_feedback_service.get_session_feedback(session_id)

    assert len(result) == 2
    # Verify JOIN operation was called
    mock_query.join.assert_called_once()


def test_get_feedback_with_message_details(message_feedback_service, mock_db):
    """Test getting feedback with detailed message information"""
    feedback_id = "feedback-789"
    
    # Create mock result tuple (feedback, message)
    mock_feedback = MessageFeedback(
        id=feedback_id, 
        message_id="msg-123",
        feedback_type=FeedbackType.THUMBS_UP,
        comment="Great!",
        created_at=datetime(2023, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
        updated_at=datetime(2023, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    )
    mock_message = ChatMessage(
        id="msg-123", 
        session_id="session-456", 
        role="assistant",
        content="Test content",
        created_at=datetime(2023, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    )
    
    mock_result_tuple = (mock_feedback, mock_message)
    
    # Mock the complex query with joins (removed ChatMessage.is_active filter)
    mock_query = Mock()
    mock_query.join.return_value.filter.return_value.first.return_value = mock_result_tuple
    mock_db.query.return_value = mock_query

    result = message_feedback_service.get_feedback_with_message_details(feedback_id)

    assert result is not None
    assert result.feedback.id == feedback_id
    assert result.message.id == "msg-123"
    assert result.feedback.feedback_type == FeedbackType.THUMBS_UP
    assert result.message.session_id == "session-456"


def test_not_found_scenarios(message_feedback_service, mock_db):
    """Test various not-found scenarios across different methods"""
    # Test get_feedback not found
    mock_query = Mock()
    mock_query.filter.return_value.filter.return_value.first.return_value = None
    mock_db.query.return_value = mock_query
    
    result = message_feedback_service.get_feedback("nonexistent-feedback")
    assert result is None
    
    # Test get_feedback_with_message_details not found (removed ChatMessage.is_active filter)
    mock_query_detailed = Mock()
    mock_query_detailed.join.return_value.filter.return_value.first.return_value = None
    mock_db.query.return_value = mock_query_detailed
    
    result = message_feedback_service.get_feedback_with_message_details("nonexistent-feedback")
    assert result is None