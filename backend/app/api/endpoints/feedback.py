"""
API endpoints for Message Feedback system
"""

from typing import List, Optional
from datetime import datetime
import json
import logging
import hashlib
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.domain.entities.feedback_entities import (
    FeedbackSubmissionRequest,
    FeedbackResponse,
    FeedbackWithMessageDetails,
    AdminFeedbackListResponse,
    AdminFeedbackListItem,
    FeedbackStatistics,
    ErrorResponse,
)
from app.core.dependencies import get_redis_client
from app.core.config import settings
from app.domain.entities.database import get_db
from app.infrastructure.database.message_feedback_service import MessageFeedbackService
from app.domain.entities.database import MessageFeedback


router = APIRouter(prefix="/api/v1", tags=["feedback"])


def convert_feedback_to_response(feedback: MessageFeedback) -> FeedbackResponse:
    """Convert MessageFeedback SQLAlchemy model to FeedbackResponse Pydantic model"""
    return FeedbackResponse.model_validate(feedback)


@router.post(
    "/feedback",
    response_model=FeedbackResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        404: {"model": ErrorResponse, "description": "Message not found"},
        422: {"model": ErrorResponse, "description": "Validation error"},
    },
)
async def create_feedback(
    request: FeedbackSubmissionRequest, db: Session = Depends(get_db)
):
    """
    Create feedback for a chat message.

    - **message_id**: ID of the message to provide feedback for
    - **feedback_type**: thumbs_up, thumbs_down, or report_issue
    - **issue_category**: Required for thumbs_down/report_issue (accuracy, bug, inappropriate, other)
    - **comment**: Optional user comment
    - **rating**: Optional rating 1-5 (for positive feedback)
    """
    try:
        feedback_service = MessageFeedbackService(db)

        feedback = feedback_service.create_feedback(
            message_id=request.message_id,
            feedback_type=request.feedback_type.value,
            rating=request.rating,
            issue_category=(
                request.issue_category.value if request.issue_category else None
            ),
            comment=request.comment,
        )

        return convert_feedback_to_response(feedback)

    except ValueError as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        else:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)
            )


@router.get(
    "/feedback/{feedback_id}",
    response_model=FeedbackResponse,
    responses={404: {"model": ErrorResponse, "description": "Feedback not found"}},
)
async def get_feedback(feedback_id: str, db: Session = Depends(get_db)):
    """
    Retrieve specific feedback by ID.
    """
    feedback_service = MessageFeedbackService(db)
    feedback = feedback_service.get_feedback(feedback_id)

    if not feedback:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Feedback with ID {feedback_id} not found",
        )

    return convert_feedback_to_response(feedback)


@router.get(
    "/messages/{message_id}/feedback",
    response_model=List[FeedbackResponse],
    responses={200: {"description": "List of feedback for the message (can be empty)"}},
)
async def get_message_feedback(message_id: str, db: Session = Depends(get_db)):
    """
    Retrieve all feedback for a specific message.

    Returns empty list if no feedback exists for the message.
    """
    feedback_service = MessageFeedbackService(db)
    feedback_list = feedback_service.get_message_feedback(message_id)

    return [convert_feedback_to_response(feedback) for feedback in feedback_list]


@router.get(
    "/sessions/{session_id}/feedback",
    response_model=List[FeedbackResponse],
    responses={
        200: {"description": "List of all feedback for messages in the session"}
    },
)
async def get_session_feedback(session_id: str, db: Session = Depends(get_db)):
    """
    Retrieve all feedback for messages in a chat session.

    Returns empty list if no feedback exists for the session.
    """
    feedback_service = MessageFeedbackService(db)
    feedback_list = feedback_service.get_session_feedback(session_id)

    return [convert_feedback_to_response(feedback) for feedback in feedback_list]


@router.get(
    "/admin/feedback/{feedback_id}/details",
    response_model=FeedbackWithMessageDetails,
    responses={404: {"model": ErrorResponse, "description": "Feedback not found"}},
    tags=["admin"],
)
async def get_feedback_with_message_details(
    feedback_id: str, db: Session = Depends(get_db)
):
    """
    Retrieve feedback with detailed message context (admin endpoint).

    Includes the full message content and session information.
    """
    feedback_service = MessageFeedbackService(db)
    result = feedback_service.get_feedback_with_message_details(feedback_id)

    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Feedback with ID {feedback_id} not found",
        )

    # Use model_validate for base feedback data, then add message details
    base_feedback = FeedbackResponse.model_validate(result.feedback)
    return FeedbackWithMessageDetails(
        **base_feedback.model_dump(),
        message_content=result.message.content,
        message_role=result.message.role,
        session_id=result.message.session_id,
    )


@router.get(
    "/admin/feedback",
    response_model=AdminFeedbackListResponse,
    responses={
        422: {"model": ErrorResponse, "description": "Invalid query parameters"},
    },
    tags=["admin"],
)
async def get_admin_feedback_list(
    db: Session = Depends(get_db),
    limit: int = Query(
        50, ge=1, le=100, description="Number of items per page (1-100)"
    ),
    offset: int = Query(0, ge=0, description="Number of items to skip"),
    feedback_type: Optional[str] = Query(
        None,
        description="Filter by feedback type (thumbs_up, thumbs_down, report_issue)",
    ),
    issue_category: Optional[str] = Query(
        None,
        description="Filter by issue category (accuracy, bug, inappropriate, other)",
    ),
    date_from: Optional[datetime] = Query(
        None, description="Filter feedback from this date"
    ),
    date_to: Optional[datetime] = Query(
        None, description="Filter feedback up to this date"
    ),
    rating_min: Optional[int] = Query(
        None, ge=1, le=5, description="Minimum rating (1-5)"
    ),
    rating_max: Optional[int] = Query(
        None, ge=1, le=5, description="Maximum rating (1-5)"
    ),
    sort_by: str = Query(
        "created_at", description="Sort by field (created_at, rating, feedback_type)"
    ),
    sort_order: str = Query("desc", description="Sort order (asc, desc)"),
):
    """
    Get paginated list of all feedback for admin panel.

    Returns feedback with message context for efficient admin management.
    Supports filtering, sorting, and pagination for large datasets.

    **Admin only endpoint** - includes message content and session details.
    """
    try:
        feedback_service = MessageFeedbackService(db)

        # Validate rating range
        if (
            rating_min is not None
            and rating_max is not None
            and rating_min > rating_max
        ):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="rating_min cannot be greater than rating_max",
            )

        # Validate sort parameters
        valid_sort_fields = ["created_at", "rating", "feedback_type"]
        if sort_by not in valid_sort_fields:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid sort_by field. Valid options: {', '.join(valid_sort_fields)}",
            )

        valid_sort_orders = ["asc", "desc"]
        if sort_order not in valid_sort_orders:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid sort_order. Valid options: {', '.join(valid_sort_orders)}",
            )

        # Get data from service
        results, total_count = feedback_service.get_all_feedback(
            limit=limit,
            offset=offset,
            feedback_type=feedback_type,
            issue_category=issue_category,
            date_from=date_from,
            date_to=date_to,
            rating_min=rating_min,
            rating_max=rating_max,
            sort_by=sort_by,
            sort_order=sort_order,
        )

        # Convert to response format
        items = []
        for feedback, message in results:
            base_feedback = FeedbackResponse.model_validate(feedback)
            admin_item = AdminFeedbackListItem(
                **base_feedback.model_dump(),
                message_content=message.content,
                message_role=message.role,
                session_id=message.session_id,
            )
            items.append(admin_item)

        return AdminFeedbackListResponse(
            items=items,
            total=total_count,
            limit=limit,
            offset=offset,
            has_more=offset + len(items) < total_count,
        )

    except ValueError as e:
        if "Invalid feedback_type" in str(e) or "Invalid issue_category" in str(e):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal server error",
            )


@router.get(
    "/admin/feedback/statistics",
    response_model=FeedbackStatistics,
    responses={
        422: {"model": ErrorResponse, "description": "Invalid query parameters"},
    },
    tags=["admin"],
)
async def get_feedback_statistics(
    db: Session = Depends(get_db),
    redis_client=Depends(get_redis_client),
    date_from: Optional[datetime] = Query(
        None, description="Statistics from this date"
    ),
    date_to: Optional[datetime] = Query(None, description="Statistics up to this date"),
):
    """
    Get aggregated feedback statistics for admin dashboard.

    Returns comprehensive statistics including:
    - Total feedback counts by type
    - Average ratings
    - Issue category distribution
    - Recent feedback trends

    **Cached for 15 minutes** for optimal performance.
    **Admin only endpoint** - provides aggregated insights.
    """
    try:
        # Generate deterministic cache key based on parameters
        cache_params = {
            "date_from": date_from.isoformat() if date_from else None,
            "date_to": date_to.isoformat() if date_to else None,
        }
        # Use deterministic hashing to ensure consistent cache keys across restarts
        params_str = json.dumps(cache_params, sort_keys=True)
        
        # Use MD5 for fast, deterministic cache key hashing (non-cryptographic use)
        cache_hash = hashlib.md5(params_str.encode('utf-8')).hexdigest()
        cache_key = f"narada:feedback_statistics:{cache_hash}"

        # Try to get from cache first (15 minute TTL)
        if redis_client:
            try:
                cached_stats = redis_client.get(cache_key)
                if cached_stats:
                    stats_data = json.loads(cached_stats)
                    return FeedbackStatistics(**stats_data)
            except (json.JSONDecodeError, KeyError, TypeError) as e:
                logging.warning(f"Cache data parsing error for key {cache_key}: {e}")
            except Exception as e:
                logging.error(f"Cache read error for key {cache_key}: {e}")

        # Compute statistics from database
        feedback_service = MessageFeedbackService(db)
        stats_data = feedback_service.get_feedback_statistics(
            date_from=date_from, date_to=date_to
        )

        # Cache the result for configured duration
        if redis_client:
            try:
                redis_client.setex(cache_key, settings.FEEDBACK_STATS_CACHE_TTL, json.dumps(stats_data))
            except (json.JSONEncodeError, TypeError) as e:
                logging.warning(
                    f"Cache data serialization error for key {cache_key}: {e}"
                )
            except Exception as e:
                logging.error(f"Cache write error for key {cache_key}: {e}")

        return FeedbackStatistics(**stats_data)

    except ValueError as e:
        # Handle validation errors from service layer (e.g., invalid date ranges)
        logging.warning(f"Validation error in statistics computation: {e}")
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)
        )
    except Exception as e:
        # Log the actual error for debugging while returning generic message to client
        logging.error(
            f"Unexpected error while computing statistics: {type(e).__name__}: {e}"
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error while computing statistics",
        )
