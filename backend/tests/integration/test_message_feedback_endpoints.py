"""
Integration tests for Message Feedback API endpoints using testcontainers.

These tests use TDD approach - write tests first, then implement endpoints.
Tests cover the complete flow: API → Service → Database using real PostgreSQL container.
"""





import pytest
from fastapi.testclient import TestClient

# Ensure backend root is on sys.path


import main
from app.domain.entities.database import ChatSession, ChatMessage, MessageFeedback, FeedbackType, IssueCategory
from app.infrastructure.database.chat_history_service import ChatHistoryService


@pytest.fixture
def client():
    """FastAPI test client"""
    return TestClient(main.app)


@pytest.fixture
def sample_session_and_message(db_session):
    """Create a sample chat session and message for testing feedback"""
    # Create chat session
    chat_service = ChatHistoryService(db=db_session)
    session = chat_service.create_session("test-session-123", "student", "Test Session")
    
    # Create assistant message that can receive feedback
    message = chat_service.add_message(
        session_id="test-session-123",
        role="assistant", 
        content="This is a helpful assistant response about mathematics.",
        sources=[{"title": "Math Book", "page": 15}]
    )
    
    db_session.commit()
    return session, message


class TestCreateFeedbackEndpoint:
    """Test POST /api/v1/feedback endpoint - TDD approach"""

    def test_create_positive_feedback_success(self, client, sample_session_and_message, db_session):
        """Test creating positive feedback (thumbs up) - Happy path"""
        session, message = sample_session_and_message
        
        payload = {
            "message_id": message.id,
            "feedback_type": "thumbs_up",
            "comment": "Very helpful explanation!"
        }
        
        response = client.post("/api/v1/feedback", json=payload)
        
        # Expected: 201 Created with feedback details
        assert response.status_code == 201
        
        response_data = response.json()
        assert response_data["message_id"] == message.id
        assert response_data["feedback_type"] == "thumbs_up"
        assert response_data["comment"] == "Very helpful explanation!"
        assert response_data["issue_category"] is None
        assert "id" in response_data
        assert "created_at" in response_data
        
        # Verify feedback was saved to database
        feedback = db_session.query(MessageFeedback).filter(
            MessageFeedback.message_id == message.id,
            MessageFeedback.is_active == True
        ).first()
        assert feedback is not None
        assert feedback.feedback_type == FeedbackType.THUMBS_UP
        assert feedback.comment == "Very helpful explanation!"

    def test_create_negative_feedback_with_issue_category(self, client, sample_session_and_message, db_session):
        """Test creating negative feedback with issue category - Full negative flow"""
        session, message = sample_session_and_message
        
        payload = {
            "message_id": message.id,
            "feedback_type": "thumbs_down",
            "issue_category": "accuracy",
            "comment": "The mathematical formula provided is incorrect."
        }
        
        response = client.post("/api/v1/feedback", json=payload)
        
        # Expected: 201 Created with issue details
        assert response.status_code == 201
        
        response_data = response.json()
        assert response_data["message_id"] == message.id
        assert response_data["feedback_type"] == "thumbs_down"
        assert response_data["issue_category"] == "accuracy"
        assert response_data["comment"] == "The mathematical formula provided is incorrect."
        
        # Verify in database
        feedback = db_session.query(MessageFeedback).filter(
            MessageFeedback.message_id == message.id,
            MessageFeedback.is_active == True
        ).first()
        assert feedback.feedback_type == FeedbackType.THUMBS_DOWN
        assert feedback.issue_category == IssueCategory.ACCURACY

    def test_create_report_issue_feedback(self, client, sample_session_and_message, db_session):
        """Test creating report issue feedback - Report flow"""
        session, message = sample_session_and_message
        
        payload = {
            "message_id": message.id,
            "feedback_type": "report_issue",
            "issue_category": "inappropriate",
            "comment": "Response contains inappropriate content for students."
        }
        
        response = client.post("/api/v1/feedback", json=payload)
        
        assert response.status_code == 201
        
        response_data = response.json()
        assert response_data["feedback_type"] == "report_issue"
        assert response_data["issue_category"] == "inappropriate"
        
        # Verify in database
        feedback = db_session.query(MessageFeedback).filter(
            MessageFeedback.message_id == message.id,
            MessageFeedback.is_active == True
        ).first()
        assert feedback.feedback_type == FeedbackType.REPORT_ISSUE
        assert feedback.issue_category == IssueCategory.INAPPROPRIATE

    def test_create_feedback_message_not_found(self, client, db_session):
        """Test creating feedback for non-existent message - Error case"""
        payload = {
            "message_id": "nonexistent-message-id",
            "feedback_type": "thumbs_up",
            "comment": "Great response!"
        }
        
        response = client.post("/api/v1/feedback", json=payload)
        
        # Expected: 404 Not Found
        assert response.status_code == 404
        
        response_data = response.json()
        assert "detail" in response_data
        assert "not found" in response_data["detail"].lower()

    def test_create_feedback_invalid_feedback_type(self, client, sample_session_and_message):
        """Test creating feedback with invalid feedback type - Validation error"""
        session, message = sample_session_and_message
        
        payload = {
            "message_id": message.id,
            "feedback_type": "invalid_type",
            "comment": "Test comment"
        }
        
        response = client.post("/api/v1/feedback", json=payload)
        
        # Expected: 422 Unprocessable Entity (validation error)
        assert response.status_code == 422
        
        response_data = response.json()
        assert "detail" in response_data

    def test_create_feedback_invalid_issue_category(self, client, sample_session_and_message):
        """Test creating feedback with invalid issue category - Validation error"""
        session, message = sample_session_and_message
        
        payload = {
            "message_id": message.id,
            "feedback_type": "thumbs_down",
            "issue_category": "invalid_category",
            "comment": "Test comment"
        }
        
        response = client.post("/api/v1/feedback", json=payload)
        
        # Expected: 422 Unprocessable Entity
        assert response.status_code == 422

    def test_create_feedback_missing_required_fields(self, client):
        """Test creating feedback with missing required fields - Validation error"""
        payload = {
            "comment": "Missing message_id and feedback_type"
        }
        
        response = client.post("/api/v1/feedback", json=payload)
        
        # Expected: 422 Unprocessable Entity
        assert response.status_code == 422
        
        response_data = response.json()
        assert "detail" in response_data


class TestGetFeedbackEndpoints:
    """Test GET feedback endpoints - TDD approach"""

    def test_get_feedback_by_id(self, client, sample_session_and_message, db_session):
        """Test GET /api/v1/feedback/{feedback_id} - Retrieve specific feedback"""
        session, message = sample_session_and_message
        
        # First create feedback via API
        create_payload = {
            "message_id": message.id,
            "feedback_type": "thumbs_up",
            "comment": "Excellent explanation!"
        }
        
        create_response = client.post("/api/v1/feedback", json=create_payload)
        assert create_response.status_code == 201
        
        feedback_id = create_response.json()["id"]
        
        # Retrieve it via API - this implicitly tests persistence
        response = client.get(f"/api/v1/feedback/{feedback_id}")
        
        assert response.status_code == 200
        
        response_data = response.json()
        assert response_data["id"] == feedback_id
        assert response_data["message_id"] == message.id
        assert response_data["feedback_type"] == "thumbs_up"
        assert response_data["comment"] == "Excellent explanation!"

    def test_get_feedback_not_found(self, client, db_session):
        """Test GET /api/v1/feedback/{feedback_id} - Feedback not found"""
        response = client.get("/api/v1/feedback/nonexistent-feedback-id")
        
        # Expected: 404 Not Found
        assert response.status_code == 404
        
        response_data = response.json()
        assert "detail" in response_data

    def test_get_message_feedback_list(self, client, sample_session_and_message, db_session):
        """Test GET /api/v1/messages/{message_id}/feedback - List all feedback for message"""
        session, message = sample_session_and_message
        
        # Create multiple feedback entries for the same message
        feedback_entries = [
            {
                "message_id": message.id,
                "feedback_type": "thumbs_up", 
                "comment": "Great response!"
            },
            {
                "message_id": message.id,
                "feedback_type": "thumbs_down",
                "issue_category": "accuracy",
                "comment": "Information seems incorrect"
            }
        ]
        
        for payload in feedback_entries:
            response = client.post("/api/v1/feedback", json=payload)
            assert response.status_code == 201
        
        # Retrieve all feedback for the message
        response = client.get(f"/api/v1/messages/{message.id}/feedback")
        
        assert response.status_code == 200
        
        response_data = response.json()
        assert len(response_data) == 2
        
        # Verify both feedback entries are returned
        feedback_types = [item["feedback_type"] for item in response_data]
        assert "thumbs_up" in feedback_types
        assert "thumbs_down" in feedback_types

    def test_get_session_feedback_list(self, client, sample_session_and_message, db_session):
        """Test GET /api/v1/sessions/{session_id}/feedback - List all feedback for session"""
        session, message = sample_session_and_message
        
        # Create feedback for the message
        payload = {
            "message_id": message.id,
            "feedback_type": "thumbs_up",
            "comment": "Session feedback test"
        }
        
        response = client.post("/api/v1/feedback", json=payload)
        assert response.status_code == 201
        
        # Retrieve all feedback for the session
        response = client.get(f"/api/v1/sessions/{session.session_id}/feedback")
        
        assert response.status_code == 200
        
        response_data = response.json()
        assert len(response_data) >= 1
        assert response_data[0]["feedback_type"] == "thumbs_up"
        assert response_data[0]["comment"] == "Session feedback test"


class TestFeedbackEndpointsEdgeCases:
    """Test edge cases and complex scenarios"""

    def test_multiple_feedback_same_message(self, client, sample_session_and_message, db_session):
        """Test that multiple feedback entries can be created for the same message"""
        session, message = sample_session_and_message
        
        # Create first feedback
        payload1 = {
            "message_id": message.id,
            "feedback_type": "thumbs_up",
            "comment": "Initially helpful"
        }
        
        response1 = client.post("/api/v1/feedback", json=payload1)
        assert response1.status_code == 201
        
        # Create second feedback for same message
        payload2 = {
            "message_id": message.id,
            "feedback_type": "thumbs_down",
            "issue_category": "accuracy",
            "comment": "Actually, found an error"
        }
        
        response2 = client.post("/api/v1/feedback", json=payload2)
        assert response2.status_code == 201
        
        # Verify both exist in database
        feedback_count = db_session.query(MessageFeedback).filter(
            MessageFeedback.message_id == message.id,
            MessageFeedback.is_active == True
        ).count()
        assert feedback_count == 2

    def test_feedback_with_empty_comment(self, client, sample_session_and_message):
        """Test creating feedback with empty comment should still work"""
        session, message = sample_session_and_message
        
        payload = {
            "message_id": message.id,
            "feedback_type": "thumbs_up"
            # No comment field
        }
        
        response = client.post("/api/v1/feedback", json=payload)
        
        # Should still succeed - comment is optional
        assert response.status_code == 201
        
        response_data = response.json()
        assert response_data["comment"] is None


class TestAdminFeedbackEndpoints:
    """Test admin-specific feedback endpoints"""

    def test_get_feedback_with_message_details_success(self, client, sample_session_and_message, db_session):
        """Test admin endpoint returns feedback with full message context"""
        session, message = sample_session_and_message
        
        # Create a feedback first
        payload = {
            "message_id": message.id,
            "feedback_type": "thumbs_down",
            "issue_category": "accuracy",
            "comment": "The response was not accurate"
        }
        
        create_response = client.post("/api/v1/feedback", json=payload)
        assert create_response.status_code == 201
        feedback_id = create_response.json()["id"]
        
        # Test the admin endpoint
        response = client.get(f"/api/v1/admin/feedback/{feedback_id}/details")
        
        assert response.status_code == 200
        data = response.json()
        
        # Validate feedback data
        assert data["id"] == feedback_id
        assert data["message_id"] == message.id
        assert data["feedback_type"] == "thumbs_down"
        assert data["issue_category"] == "accuracy"
        assert data["comment"] == "The response was not accurate"
        assert data["rating"] is None
        assert "created_at" in data
        assert "updated_at" in data
        
        # Validate message context data (this is what makes it admin-specific)
        assert data["message_content"] == message.content
        assert data["message_role"] == message.role
        assert data["session_id"] == session.session_id

    def test_get_feedback_with_message_details_not_found(self, client, db_session):
        """Test admin endpoint returns 404 for non-existent feedback"""
        non_existent_id = "00000000-0000-0000-0000-000000000000"
        
        response = client.get(f"/api/v1/admin/feedback/{non_existent_id}/details")
        
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_get_feedback_with_message_details_positive_feedback(self, client, sample_session_and_message, db_session):
        """Test admin endpoint with positive feedback including rating"""
        session, message = sample_session_and_message
        
        # Create positive feedback with rating
        payload = {
            "message_id": message.id,
            "feedback_type": "thumbs_up",
            "comment": "Excellent response!",
            "rating": 5
        }
        
        create_response = client.post("/api/v1/feedback", json=payload)
        assert create_response.status_code == 201
        feedback_id = create_response.json()["id"]
        
        # Test admin endpoint
        response = client.get(f"/api/v1/admin/feedback/{feedback_id}/details")
        
        assert response.status_code == 200
        data = response.json()
        
        # Validate positive feedback specifics
        assert data["feedback_type"] == "thumbs_up"
        assert data["issue_category"] is None  # Not applicable for positive feedback
        assert data["comment"] == "Excellent response!"
        assert data["rating"] == 5
        
        # Validate message context is included
        assert data["message_content"] == message.content
        assert data["message_role"] == message.role
        assert data["session_id"] == session.session_id

    def test_get_feedback_with_message_details_report_issue(self, client, sample_session_and_message, db_session):
        """Test admin endpoint with report_issue type feedback"""
        session, message = sample_session_and_message
        
        # Create report issue feedback
        payload = {
            "message_id": message.id,
            "feedback_type": "report_issue",
            "issue_category": "inappropriate",
            "comment": "This content violates guidelines"
        }
        
        create_response = client.post("/api/v1/feedback", json=payload)
        assert create_response.status_code == 201
        feedback_id = create_response.json()["id"]
        
        # Test admin endpoint
        response = client.get(f"/api/v1/admin/feedback/{feedback_id}/details")
        
        assert response.status_code == 200
        data = response.json()
        
        # Validate report issue specifics
        assert data["feedback_type"] == "report_issue"
        assert data["issue_category"] == "inappropriate"
        assert data["comment"] == "This content violates guidelines"
        assert data["rating"] is None  # Not applicable for issue reports
        
        # Validate message context for admin investigation
        assert data["message_content"] == message.content
        assert data["message_role"] == message.role
        assert data["session_id"] == session.session_id


class TestDatabaseConstraints:
    """Test database-level constraints and validations"""

    def test_rating_constraint_valid_range(self, client, sample_session_and_message, db_session):
        """Test that valid ratings (1-5) are accepted by database constraint"""
        session, message = sample_session_and_message
        
        # Test all valid ratings
        for valid_rating in [1, 2, 3, 4, 5]:
            payload = {
                "message_id": message.id,
                "feedback_type": "thumbs_up",
                "rating": valid_rating,
                "comment": f"Rating {valid_rating} test"
            }
            
            response = client.post("/api/v1/feedback", json=payload)
            assert response.status_code == 201
            
            response_data = response.json()
            assert response_data["rating"] == valid_rating

    def test_rating_constraint_invalid_values_rejected(self, client, sample_session_and_message, db_session):
        """Test that invalid ratings are rejected via API validation"""
        session, message = sample_session_and_message
        
        # Test invalid ratings that should be rejected by API validation or database constraint
        invalid_ratings = [0, 6, -1, 10, 999]
        
        for invalid_rating in invalid_ratings:
            payload = {
                "message_id": message.id,
                "feedback_type": "thumbs_up",
                "rating": invalid_rating,
                "comment": f"Testing invalid rating {invalid_rating}"
            }
            
            response = client.post("/api/v1/feedback", json=payload)
            
            # Should be rejected with validation error
            assert response.status_code == 422
            
            error_detail = response.json()["detail"]
            # Verify the error mentions rating validation
            assert any("rating" in str(error).lower() for error in error_detail)
            
            # Verify no feedback was created in database
            feedback_count = db_session.query(MessageFeedback).filter(
                MessageFeedback.message_id == message.id,
                MessageFeedback.rating == invalid_rating
            ).count()
            assert feedback_count == 0

    def test_null_rating_allowed(self, client, sample_session_and_message, db_session):
        """Test that NULL ratings are allowed (for feedback without ratings)"""
        session, message = sample_session_and_message
        
        payload = {
            "message_id": message.id,
            "feedback_type": "thumbs_down",
            "issue_category": "accuracy",
            "comment": "No rating provided"
            # No rating field - should default to None
        }
        
        response = client.post("/api/v1/feedback", json=payload)
        assert response.status_code == 201
        
        response_data = response.json()
        assert response_data["rating"] is None