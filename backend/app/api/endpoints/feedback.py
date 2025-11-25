"""
API endpoints for Message Feedback system
"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.domain.entities.feedback_entities import (
    FeedbackSubmissionRequest,
    FeedbackResponse,
    FeedbackWithMessageDetails,
    ErrorResponse,
)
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
