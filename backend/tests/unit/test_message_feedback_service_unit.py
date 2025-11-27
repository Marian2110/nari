"""
Tests for MessageFeedbackService database operations
"""


from datetime import datetime, timezone
from unittest.mock import Mock, patch

import pytest

# Ensure backend root on path


from app.infrastructure.database.message_feedback_service import MessageFeedbackService
from app.domain.entities.database import MessageFeedback, ChatMessage, ChatSession, FeedbackType, IssueCategory


class MockRow:
    """Mock class to simulate SQLAlchemy row with window function result"""
    def __init__(self, feedback, message, total_count):
        self._data = (feedback, message)
        self.total_count = total_count
        
    def __getitem__(self, index):
        return self._data[index]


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


# ==================== ADMIN ENDPOINT TESTS ====================


def test_get_all_feedback_basic_pagination(message_feedback_service, mock_db):
    """Test basic pagination functionality for get_all_feedback"""
    # Mock feedback and message data
    mock_feedback_1 = MessageFeedback(
        id="feedback-1",
        message_id="msg-1",
        feedback_type=FeedbackType.THUMBS_UP,
        created_at=datetime(2023, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
    )
    mock_message_1 = ChatMessage(
        id="msg-1",
        session_id="session-1",
        role="assistant",
        content="Great response content",
        created_at=datetime(2023, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
    )

    mock_feedback_2 = MessageFeedback(
        id="feedback-2",
        message_id="msg-2",
        feedback_type=FeedbackType.THUMBS_DOWN,
        issue_category=IssueCategory.ACCURACY,
        created_at=datetime(2023, 1, 2, 12, 0, 0, tzinfo=timezone.utc),
    )
    mock_message_2 = ChatMessage(
        id="msg-2",
        session_id="session-2",
        role="assistant",
        content="Another response content",
        created_at=datetime(2023, 1, 2, 12, 0, 0, tzinfo=timezone.utc),
    )

    # Create mock rows with total_count for new optimized query structure
    mock_rows = [
        MockRow(mock_feedback_1, mock_message_1, total_count=2),
        MockRow(mock_feedback_2, mock_message_2, total_count=2),
    ]

    # Mock the optimized query chain (now with add_columns)
    mock_main_query = Mock()
    mock_main_query.join.return_value.filter.return_value.order_by.return_value.add_columns.return_value.offset.return_value.limit.return_value.all.return_value = mock_rows

    mock_db.query.return_value = mock_main_query

    results, total_count = message_feedback_service.get_all_feedback(limit=10, offset=0)

    assert len(results) == 2
    assert total_count == 2
    assert results[0][0].id == "feedback-1"
    assert results[0][1].content == "Great response content"
    assert results[1][0].feedback_type == FeedbackType.THUMBS_DOWN
    assert results[1][1].session_id == "session-2"


def test_get_all_feedback_with_filters(message_feedback_service, mock_db):
    """Test get_all_feedback with various filters applied"""
    mock_feedback = MessageFeedback(
        id="feedback-negative",
        message_id="msg-1",
        feedback_type=FeedbackType.THUMBS_DOWN,
        issue_category=IssueCategory.ACCURACY,
        created_at=datetime(2023, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
    )
    mock_message = ChatMessage(
        id="msg-1",
        session_id="session-1",
        role="assistant",
        content="Response with accuracy issue",
        created_at=datetime(2023, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
    )

    # Create mock rows with total_count for new optimized query structure
    mock_rows = [MockRow(mock_feedback, mock_message, total_count=1)]

    # Mock the optimized query chain (now with add_columns)
    mock_main_query = Mock()
    mock_main_query.join.return_value.filter.return_value.filter.return_value.order_by.return_value.add_columns.return_value.offset.return_value.limit.return_value.all.return_value = mock_rows

    mock_db.query.return_value = mock_main_query

    # Test filtering by feedback_type and issue_category
    results, total_count = message_feedback_service.get_all_feedback(
        feedback_type="thumbs_down", issue_category="accuracy", limit=10, offset=0
    )

    assert len(results) == 1
    assert total_count == 1
    assert results[0][0].feedback_type == FeedbackType.THUMBS_DOWN
    assert results[0][0].issue_category == IssueCategory.ACCURACY


def test_get_all_feedback_date_filtering(message_feedback_service, mock_db):
    """Test date range filtering for get_all_feedback"""
    from_date = datetime(2023, 1, 1, tzinfo=timezone.utc)
    to_date = datetime(2023, 1, 31, tzinfo=timezone.utc)

    mock_feedback = MessageFeedback(
        id="feedback-in-range",
        message_id="msg-1",
        feedback_type=FeedbackType.THUMBS_UP,
        created_at=datetime(2023, 1, 15, 12, 0, 0, tzinfo=timezone.utc),
    )
    mock_message = ChatMessage(
        id="msg-1",
        session_id="session-1",
        role="assistant",
        content="Response in date range",
        created_at=datetime(2023, 1, 15, 12, 0, 0, tzinfo=timezone.utc),
    )



    # Create mock rows with total_count for new optimized query structure
    mock_rows = [MockRow(mock_feedback, mock_message, total_count=1)]

    # Mock the optimized query chain (now with add_columns)
    mock_main_query = Mock()
    mock_main_query.join.return_value.filter.return_value.filter.return_value.order_by.return_value.add_columns.return_value.offset.return_value.limit.return_value.all.return_value = mock_rows

    mock_db.query.return_value = mock_main_query

    results, total_count = message_feedback_service.get_all_feedback(
        date_from=from_date, date_to=to_date, limit=10, offset=0
    )

    assert len(results) == 1
    assert total_count == 1
    assert results[0][0].created_at == datetime(
        2023, 1, 15, 12, 0, 0, tzinfo=timezone.utc
    )


def test_get_all_feedback_rating_filtering(message_feedback_service, mock_db):
    """Test rating range filtering for get_all_feedback"""
    mock_feedback = MessageFeedback(
        id="feedback-high-rating",
        message_id="msg-1",
        feedback_type=FeedbackType.THUMBS_UP,
        rating=5,
        created_at=datetime(2023, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
    )
    mock_message = ChatMessage(
        id="msg-1",
        session_id="session-1",
        role="assistant",
        content="Highly rated response",
        created_at=datetime(2023, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
    )

    # Create mock rows with total_count for new optimized query structure
    mock_rows = [MockRow(mock_feedback, mock_message, total_count=1)]

    # Mock the optimized query chain (now with add_columns)
    mock_main_query = Mock()
    mock_main_query.join.return_value.filter.return_value.filter.return_value.order_by.return_value.add_columns.return_value.offset.return_value.limit.return_value.all.return_value = mock_rows

    mock_db.query.return_value = mock_main_query

    results, total_count = message_feedback_service.get_all_feedback(
        rating_min=4, rating_max=5, limit=10, offset=0
    )

    assert len(results) == 1
    assert total_count == 1
    assert results[0][0].rating == 5


def test_get_all_feedback_sorting(message_feedback_service, mock_db):
    """Test different sorting options for get_all_feedback"""
    mock_feedback_1 = MessageFeedback(
        id="feedback-1",
        message_id="msg-1",
        feedback_type=FeedbackType.THUMBS_UP,
        rating=3,
        created_at=datetime(2023, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
    )
    mock_message_1 = ChatMessage(
        id="msg-1",
        session_id="session-1",
        role="assistant",
        content="First",
        created_at=datetime(2023, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
    )

    mock_feedback_2 = MessageFeedback(
        id="feedback-2",
        message_id="msg-2",
        feedback_type=FeedbackType.THUMBS_UP,
        rating=5,
        created_at=datetime(2023, 1, 2, 12, 0, 0, tzinfo=timezone.utc),
    )
    mock_message_2 = ChatMessage(
        id="msg-2",
        session_id="session-2",
        role="assistant",
        content="Second",
        created_at=datetime(2023, 1, 2, 12, 0, 0, tzinfo=timezone.utc),
    )

    # Create mock rows with total_count for new optimized query structure
    mock_rows = [
        MockRow(mock_feedback_2, mock_message_2, total_count=2),
        MockRow(mock_feedback_1, mock_message_1, total_count=2),
    ]

    # Mock the optimized query chain (now with add_columns)
    mock_main_query = Mock()
    mock_main_query.join.return_value.filter.return_value.order_by.return_value.add_columns.return_value.offset.return_value.limit.return_value.all.return_value = mock_rows

    mock_db.query.return_value = mock_main_query

    results, total_count = message_feedback_service.get_all_feedback(
        sort_by="rating", sort_order="desc", limit=10, offset=0
    )

    assert len(results) == 2
    assert total_count == 2
    # Verify ordering: highest rating first
    assert results[0][0].rating == 5
    assert results[1][0].rating == 3


def test_get_all_feedback_sorting_security(message_feedback_service, mock_db):
    """Test that sorting with invalid/malicious sort_by values defaults to created_at"""
    mock_feedback = MessageFeedback(
        id="feedback-1",
        message_id="msg-1",
        feedback_type=FeedbackType.THUMBS_UP,
        created_at=datetime(2023, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
    )
    mock_message = ChatMessage(
        id="msg-1",
        session_id="session-1",
        role="assistant",
        content="Test",
        created_at=datetime(2023, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
    )

    # Create mock rows with total_count for new optimized query structure
    mock_rows = [MockRow(mock_feedback, mock_message, total_count=1)]

    # Mock the optimized query chain (now with add_columns)
    mock_main_query = Mock()
    mock_main_query.join.return_value.filter.return_value.order_by.return_value.add_columns.return_value.offset.return_value.limit.return_value.all.return_value = mock_rows

    mock_db.query.return_value = mock_main_query

    # Test with malicious sort_by values - should default to created_at safely
    malicious_values = [
        "__class__",
        "__dict__",
        "_sa_instance_state",
        "some_nonexistent_field",
        "query",  # SQLAlchemy session method
    ]

    for malicious_sort_by in malicious_values:
        # Should not raise an exception and should return results
        results, total_count = message_feedback_service.get_all_feedback(
            sort_by=malicious_sort_by, limit=10, offset=0
        )

        assert len(results) == 1
        assert total_count == 1
        # Verify that the query was called (meaning the method didn't fail)
        assert mock_main_query.join.called


def test_get_all_feedback_empty_results(message_feedback_service, mock_db):
    """Test get_all_feedback with no matching results"""
    # Mock empty results for new optimized query structure
    mock_main_query = Mock()
    mock_main_query.join.return_value.filter.return_value.order_by.return_value.add_columns.return_value.offset.return_value.limit.return_value.all.return_value = []

    mock_db.query.return_value = mock_main_query

    results, total_count = message_feedback_service.get_all_feedback(limit=10, offset=0)

    assert len(results) == 0
    assert total_count == 0


def test_get_all_feedback_invalid_enum_values(message_feedback_service, mock_db):
    """Test get_all_feedback with invalid enum values raises proper errors"""

    # Test invalid feedback_type
    with pytest.raises(ValueError, match="Invalid feedback_type"):
        message_feedback_service.get_all_feedback(feedback_type="invalid_type")

    # Test invalid issue_category
    with pytest.raises(ValueError, match="Invalid issue_category"):
        message_feedback_service.get_all_feedback(issue_category="invalid_category")


# ==================== STATISTICS ENDPOINT TESTS ====================


def test_get_feedback_statistics_empty_database(message_feedback_service, mock_db):
    """Test statistics with no feedback in database"""

    # Mock empty results for all queries
    mock_query = Mock()
    mock_query.filter.return_value.scalar.return_value = 0  # total count
    mock_query.filter.return_value.group_by.return_value.all.return_value = (
        []
    )  # type counts
    mock_query.filter.return_value.filter.return_value.scalar.return_value = (
        None  # avg rating
    )
    mock_query.filter.return_value.filter.return_value.group_by.return_value.all.return_value = (
        []
    )  # issue categories

    mock_db.query.return_value = mock_query

    result = message_feedback_service.get_feedback_statistics()

    assert result["total_feedback"] == 0
    assert result["thumbs_up"] == 0
    assert result["thumbs_down"] == 0
    assert result["report_issue"] == 0
    assert result["average_rating"] is None
    assert result["issue_categories"] == {}
    assert result["recent_feedback_count"] == 0


def test_get_feedback_statistics_with_data(message_feedback_service, mock_db):
    """Test statistics calculation with mixed feedback data"""

    # Track call count to return different mocks for different queries
    call_count = 0

    def mock_query_side_effect(*args):
        nonlocal call_count
        call_count += 1

        mock_query = Mock()

        # 1st call: Total count
        if call_count == 1:
            mock_query.filter.return_value.scalar.return_value = 5
        # 2nd call: Type counts
        elif call_count == 2:
            mock_query.filter.return_value.group_by.return_value.all.return_value = [
                (FeedbackType.THUMBS_UP, 2),
                (FeedbackType.THUMBS_DOWN, 2),
                (FeedbackType.REPORT_ISSUE, 1),
            ]
        # 3rd call: Average rating
        elif call_count == 3:
            mock_query.filter.return_value.filter.return_value.scalar.return_value = 4.0
        # 4th call: Issue categories
        elif call_count == 4:
            mock_query.filter.return_value.filter.return_value.group_by.return_value.all.return_value = [
                (IssueCategory.ACCURACY, 1),
                (IssueCategory.BUG, 1),
                (IssueCategory.INAPPROPRIATE, 1),
            ]
        # 5th call: Recent count
        elif call_count == 5:
            mock_query.filter.return_value.scalar.return_value = 2

        return mock_query

    mock_db.query.side_effect = mock_query_side_effect

    result = message_feedback_service.get_feedback_statistics()

    assert result["total_feedback"] == 5
    assert result["thumbs_up"] == 2
    assert result["thumbs_down"] == 2
    assert result["report_issue"] == 1
    assert result["average_rating"] == 4.0
    assert result["issue_categories"] == {"accuracy": 1, "bug": 1, "inappropriate": 1}
    assert result["recent_feedback_count"] == 2


def test_get_feedback_statistics_with_date_filters(message_feedback_service, mock_db):
    """Test statistics with date range filtering"""
    from_date = datetime(2023, 1, 1, tzinfo=timezone.utc)
    to_date = datetime(2023, 1, 31, tzinfo=timezone.utc)

    call_count = 0

    def mock_query_side_effect(*args):
        nonlocal call_count
        call_count += 1

        mock_query = Mock()

        # 1st call: Total count
        if call_count == 1:
            mock_query.filter.return_value.scalar.return_value = 3
        # 2nd call: Type counts
        elif call_count == 2:
            mock_query.filter.return_value.group_by.return_value.all.return_value = [
                (FeedbackType.THUMBS_UP, 2),
                (FeedbackType.THUMBS_DOWN, 1),
            ]
        # 3rd call: Average rating
        elif call_count == 3:
            mock_query.filter.return_value.filter.return_value.scalar.return_value = 4.5
        # 4th call: Issue categories
        elif call_count == 4:
            mock_query.filter.return_value.filter.return_value.group_by.return_value.all.return_value = (
                []
            )
        # 5th call: Recent count
        elif call_count == 5:
            mock_query.filter.return_value.scalar.return_value = 1

        return mock_query

    mock_db.query.side_effect = mock_query_side_effect

    result = message_feedback_service.get_feedback_statistics(
        date_from=from_date, date_to=to_date
    )

    assert result["total_feedback"] == 3
    assert result["thumbs_up"] == 2
    assert result["thumbs_down"] == 1
    assert result["report_issue"] == 0
    assert result["average_rating"] == 4.5


def test_get_feedback_statistics_no_ratings(message_feedback_service, mock_db):
    """Test statistics when no ratings are present"""

    call_count = 0

    def mock_query_side_effect(*args):
        nonlocal call_count
        call_count += 1

        mock_query = Mock()

        # 1st call: Total count
        if call_count == 1:
            mock_query.filter.return_value.scalar.return_value = 2
        # 2nd call: Type counts
        elif call_count == 2:
            mock_query.filter.return_value.group_by.return_value.all.return_value = [
                (FeedbackType.THUMBS_DOWN, 2)
            ]
        # 3rd call: Average rating (no ratings)
        elif call_count == 3:
            mock_query.filter.return_value.filter.return_value.scalar.return_value = (
                None
            )
        # 4th call: Issue categories
        elif call_count == 4:
            mock_query.filter.return_value.filter.return_value.group_by.return_value.all.return_value = [
                (IssueCategory.ACCURACY, 2)
            ]
        # 5th call: Recent count
        elif call_count == 5:
            mock_query.filter.return_value.scalar.return_value = 1

        return mock_query

    mock_db.query.side_effect = mock_query_side_effect

    result = message_feedback_service.get_feedback_statistics()

    assert result["total_feedback"] == 2
    assert result["thumbs_up"] == 0
    assert result["thumbs_down"] == 2
    assert result["average_rating"] is None  # No ratings available
    assert result["issue_categories"] == {"accuracy": 2}
