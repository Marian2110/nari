"""
Feedback domain entities - Business models for message feedback system
"""
from datetime import datetime
from typing import Optional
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


class ErrorResponse(BaseModel):
    """Standard error response"""
    detail: str = Field(..., description="Error message")
    error_code: Optional[str] = Field(None, description="Specific error code")