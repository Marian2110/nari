"""
Message feedback service for managing feedback on chat messages
"""
from dataclasses import dataclass
from typing import List, Optional, Tuple
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session
from sqlalchemy import func, desc, asc, and_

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

    def get_all_feedback(
        self,
        limit: int = 50,
        offset: int = 0,
        feedback_type: Optional[str] = None,
        issue_category: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        rating_min: Optional[int] = None,
        rating_max: Optional[int] = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
    ) -> Tuple[List[Tuple[MessageFeedback, ChatMessage]], int]:
        """
        Get paginated list of all feedback with message details for admin panel.

        Returns:
            Tuple of (list of (feedback, message) tuples, total_count)
        """
        # Base query with JOIN to get message details in one query
        base_query = (
            self.db.query(MessageFeedback, ChatMessage)
            .join(ChatMessage, MessageFeedback.message_id == ChatMessage.id)
            .filter(MessageFeedback.is_active.is_(True))
        )

        # Apply filters
        filters = []

        if feedback_type:
            feedback_type_enum = self._string_to_feedback_type(feedback_type)
            filters.append(MessageFeedback.feedback_type == feedback_type_enum)

        if issue_category:
            issue_category_enum = self._string_to_issue_category(issue_category)
            filters.append(MessageFeedback.issue_category == issue_category_enum)

        if date_from:
            filters.append(MessageFeedback.created_at >= date_from)

        if date_to:
            filters.append(MessageFeedback.created_at <= date_to)

        if rating_min is not None:
            filters.append(MessageFeedback.rating >= rating_min)

        if rating_max is not None:
            filters.append(MessageFeedback.rating <= rating_max)

        if filters:
            base_query = base_query.filter(and_(*filters))

        # Apply sorting with whitelisted columns for security
        allowed_sort_columns = {
            "created_at": MessageFeedback.created_at,
            "rating": MessageFeedback.rating,
            "feedback_type": MessageFeedback.feedback_type,
        }

        sort_column = allowed_sort_columns.get(sort_by, MessageFeedback.created_at)
        if sort_order.lower() == "desc":
            base_query = base_query.order_by(desc(sort_column))
        else:
            base_query = base_query.order_by(asc(sort_column))

        # Optimize: Get both count and results in single query using window function
        # Add total count as a window function to avoid separate count query
        query_with_count = base_query.add_columns(
            func.count(MessageFeedback.id).over().label("total_count")
        )

        # Apply pagination
        paginated_results = query_with_count.offset(offset).limit(limit).all()

        if not paginated_results:
            return [], 0

        # Extract results and total count (all rows will have same total_count)
        results = []
        total_count = paginated_results[0].total_count

        for row in paginated_results:
            # Extract the MessageFeedback and ChatMessage from the row
            feedback = row[0]  # MessageFeedback
            message = row[1]  # ChatMessage
            results.append((feedback, message))

        return results, total_count

    def get_feedback_statistics(
        self, date_from: Optional[datetime] = None, date_to: Optional[datetime] = None
    ) -> dict:
        """
        Get aggregated feedback statistics for admin dashboard using optimized SQL queries.

        Args:
            date_from: Optional start date filter
            date_to: Optional end date filter

        Returns:
            Dictionary with statistics including counts, averages, and distributions
        """
        # Common filters
        filters = [MessageFeedback.is_active.is_(True)]
        if date_from:
            filters.append(MessageFeedback.created_at >= date_from)
        if date_to:
            filters.append(MessageFeedback.created_at <= date_to)

        filter_condition = and_(*filters)

        # 1. Total feedback count
        total_feedback = (
            self.db.query(func.count(MessageFeedback.id))
            .filter(filter_condition)
            .scalar()
        ) or 0

        # 2. Count by feedback type
        type_counts = (
            self.db.query(MessageFeedback.feedback_type, func.count(MessageFeedback.id))
            .filter(filter_condition)
            .group_by(MessageFeedback.feedback_type)
            .all()
        )

        # Process type counts
        thumbs_up_count = 0
        thumbs_down_count = 0
        report_issue_count = 0

        for feedback_type, count in type_counts:
            if feedback_type == FeedbackType.THUMBS_UP:
                thumbs_up_count = count
            elif feedback_type == FeedbackType.THUMBS_DOWN:
                thumbs_down_count = count
            elif feedback_type == FeedbackType.REPORT_ISSUE:
                report_issue_count = count

        # 3. Average rating (only for non-null ratings)
        avg_rating_result = (
            self.db.query(func.avg(MessageFeedback.rating))
            .filter(filter_condition)
            .filter(MessageFeedback.rating.isnot(None))
            .scalar()
        )
        average_rating = float(avg_rating_result) if avg_rating_result else None

        # 4. Count by issue categories
        issue_category_counts = (
            self.db.query(
                MessageFeedback.issue_category, func.count(MessageFeedback.id)
            )
            .filter(filter_condition)
            .filter(MessageFeedback.issue_category.isnot(None))
            .group_by(MessageFeedback.issue_category)
            .all()
        )

        issue_categories = {
            category.value: count for category, count in issue_category_counts
        }

        # 5. Recent feedback count (last 24 hours)
        twenty_four_hours_ago = datetime.now(timezone.utc) - timedelta(hours=24)
        recent_filters = list(filters) + [
            MessageFeedback.created_at >= twenty_four_hours_ago
        ]

        recent_feedback_count = (
            self.db.query(func.count(MessageFeedback.id))
            .filter(and_(*recent_filters))
            .scalar()
        ) or 0

        return {
            "total_feedback": total_feedback,
            "thumbs_up": thumbs_up_count,
            "thumbs_down": thumbs_down_count,
            "report_issue": report_issue_count,
            "average_rating": average_rating,
            "issue_categories": issue_categories,
            "recent_feedback_count": recent_feedback_count,
        }

    @staticmethod
    def _string_to_feedback_type(feedback_type_str: str) -> FeedbackType:
        """Convert string to FeedbackType enum"""
        try:
            return FeedbackType(feedback_type_str)
        except ValueError:
            valid_options = ", ".join([ft.value for ft in FeedbackType])
            raise ValueError(
                f"Invalid feedback_type: {feedback_type_str}. Valid options are: {valid_options}"
            )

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
