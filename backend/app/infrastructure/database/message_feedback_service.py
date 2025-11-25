"""
Message feedback service for managing feedback on chat messages
"""
from dataclasses import dataclass
from typing import List, Optional

from sqlalchemy.orm import Session

from app.domain.entities.database import MessageFeedback, ChatMessage, FeedbackType, IssueCategory


@dataclass
class FeedbackWithMessage:
    """Container for feedback with associated message details"""
    feedback: MessageFeedback
    message: ChatMessage


class MessageFeedbackService:
    """Service for managing message feedback"""

    def __init__(self, db: Session):
        self.db = db

    def create_feedback(
        self,
        message_id: str,
        feedback_type: str,
        rating: Optional[int] = None,
        issue_category: Optional[str] = None,
        comment: Optional[str] = None
    ) -> MessageFeedback:
        """Create a new feedback for a message"""
        # Check if message exists
        message = self.db.query(ChatMessage).filter(ChatMessage.id == message_id).first()
        if not message:
            raise ValueError(f"Message with ID {message_id} not found")
        
        # Convert string to enum using helper methods
        feedback_type_enum = self._string_to_feedback_type(feedback_type)
        issue_category_enum = self._string_to_issue_category(issue_category)
        
        feedback = MessageFeedback(
            message_id=message_id,
            feedback_type=feedback_type_enum,
            rating=rating,
            issue_category=issue_category_enum,
            comment=comment
        )
        self.db.add(feedback)
        self.db.commit()
        self.db.refresh(feedback)
        return feedback

    def get_feedback(self, feedback_id: str) -> Optional[MessageFeedback]:
        """Get feedback by ID"""
        return (
            self.db.query(MessageFeedback)
            .filter(MessageFeedback.id == feedback_id)
            .filter(MessageFeedback.is_active.is_(True))
            .first()
        )

    def get_message_feedback(self, message_id: str) -> List[MessageFeedback]:
        """Get all active feedback for a message"""
        return (
            self.db.query(MessageFeedback)
            .filter(MessageFeedback.message_id == message_id)
            .filter(MessageFeedback.is_active.is_(True))
            .order_by(MessageFeedback.created_at)
            .all()
        )

    def get_session_feedback(self, session_id: str) -> List[MessageFeedback]:
        """Get all feedback for messages in a session"""
        return (
            self.db.query(MessageFeedback)
            .join(ChatMessage, MessageFeedback.message_id == ChatMessage.id)
            .filter(
                ChatMessage.session_id == session_id,
                MessageFeedback.is_active.is_(True)
            )
            .order_by(MessageFeedback.created_at)
            .all()
        )

    def get_feedback_with_message_details(self, feedback_id: str) -> Optional[FeedbackWithMessage]:
        """Get feedback with associated message details (for admin panel)"""
        result = (
            self.db.query(MessageFeedback, ChatMessage)
            .join(ChatMessage, MessageFeedback.message_id == ChatMessage.id)
            .filter(
                MessageFeedback.id == feedback_id,
                MessageFeedback.is_active.is_(True)
            )
            .first()
        )
        if not result:
            return None
            
        feedback, message = result
        return FeedbackWithMessage(feedback=feedback, message=message)

    @staticmethod
    def _string_to_feedback_type(feedback_type_str: str) -> FeedbackType:
        """Convert string to FeedbackType enum"""
        try:
            return FeedbackType(feedback_type_str)
        except ValueError:
            valid_options = ', '.join([ft.value for ft in FeedbackType])
            raise ValueError(f"Invalid feedback_type: {feedback_type_str}. Valid options are: {valid_options}")
    
    @staticmethod
    def _string_to_issue_category(issue_category_str: Optional[str]) -> Optional[IssueCategory]:
        """Convert string to IssueCategory enum"""
        if not issue_category_str:
            return None
        try:
            return IssueCategory(issue_category_str)
        except ValueError:
            valid_options = ', '.join([ic.value for ic in IssueCategory])
            raise ValueError(f"Invalid issue_category: {issue_category_str}. Valid options are: {valid_options}")