"""
Feedback domain entities - Business models for message feedback system
"""
from datetime import datetime
from typing import Optional, List, Dict
from pydantic import BaseModel, Field

from app.domain.entities.database import FeedbackType, IssueCategory


class FeedbackSubmissionRequest(BaseModel):
    """Request to create message feedback"""
    message_id: str = Field(..., description="ID of the message to provide feedback for")
    feedback_type: FeedbackType = Field(..., description="Type of feedback")
    issue_category: Optional[IssueCategory] = Field(None, description="Category of issue (for negative feedback)")
    comment: Optional[str] = Field(None, max_length=1000, description="Optional comment")
    rating: Optional[int] = Field(None, ge=1, le=5, description="Rating from 1-5 (for positive feedback)")


class FeedbackResponse(BaseModel):
    """Feedback data response"""
    id: str = Field(..., description="Unique feedback ID")
    message_id: str = Field(..., description="ID of the message")
    feedback_type: str = Field(..., description="Type of feedback")
    issue_category: Optional[str] = Field(None, description="Issue category if applicable")
    comment: Optional[str] = Field(None, description="User comment")
    rating: Optional[int] = Field(None, description="Rating if provided")
    created_at: datetime = Field(..., description="When feedback was created")
    updated_at: datetime = Field(..., description="When feedback was last updated")

    class Config:
        from_attributes = True


class FeedbackWithMessageDetails(FeedbackResponse):
    """Extended feedback with message context"""
    message_content: str = Field(..., description="Content of the message")
    message_role: str = Field(..., description="Role of the message (user/assistant)")
    session_id: str = Field(..., description="Session ID of the message")


# ==================== ADMIN ENDPOINTS DTOs ====================


class AdminFeedbackListItem(FeedbackResponse):
    """Feedback item for admin list with message context included"""

    message_content: str = Field(..., description="Content of the message")
    message_role: str = Field(..., description="Role of the message (user/assistant)")
    session_id: str = Field(..., description="Session ID of the message")


class AdminFeedbackListResponse(BaseModel):
    """Paginated response for admin feedback list"""

    items: List[AdminFeedbackListItem] = Field(
        ..., description="List of feedback items"
    )
    total: int = Field(..., description="Total number of feedback items")
    limit: int = Field(..., description="Number of items per page")
    offset: int = Field(..., description="Current offset")
    has_more: bool = Field(..., description="Whether there are more items")


class FeedbackStatistics(BaseModel):
    """Feedback statistics for admin dashboard"""

    total_feedback: int = Field(..., description="Total number of feedback items")
    thumbs_up: int = Field(..., description="Number of positive feedback")
    thumbs_down: int = Field(..., description="Number of negative feedback")
    report_issue: int = Field(..., description="Number of reported issues")
    average_rating: Optional[float] = Field(
        None, description="Average rating for positive feedback"
    )
    issue_categories: Dict[str, int] = Field(..., description="Count by issue category")
    recent_feedback_count: int = Field(..., description="Feedback in last 24 hours")


class SessionWithFeedback(BaseModel):
    """Session information with feedback summary"""

    session_id: str = Field(..., description="Session ID")
    feedback_count: int = Field(..., description="Total feedback count in session")
    thumbs_up_count: int = Field(..., description="Positive feedback count")
    thumbs_down_count: int = Field(..., description="Negative feedback count")
    report_issue_count: int = Field(..., description="Reported issues count")
    latest_feedback_at: datetime = Field(
        ..., description="Most recent feedback timestamp"
    )


class SessionsWithFeedbackResponse(BaseModel):
    """Paginated response for sessions with feedback"""

    items: List[SessionWithFeedback] = Field(..., description="List of sessions")
    total: int = Field(..., description="Total number of sessions with feedback")
    limit: int = Field(..., description="Number of items per page")
    offset: int = Field(..., description="Current offset")
    has_more: bool = Field(..., description="Whether there are more items")


class ErrorResponse(BaseModel):
    """Standard error response"""
    detail: str = Field(..., description="Error message")
    error_code: Optional[str] = Field(None, description="Specific error code")
