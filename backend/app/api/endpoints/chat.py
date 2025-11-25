import logging

from fastapi import APIRouter, Depends, Header, Request, Query, HTTPException
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.dependencies import get_chat_orchestrator
from app.domain.entities.chat_entities import RequestBody
from app.domain.entities.database import get_db
from app.application.services.chat_database_operations import (
    ChatDatabaseOperations,
    get_session_info_quick,
    delete_session,
)

logger = logging.getLogger(__name__)


class UpdateTitleRequest(BaseModel):
    title: str


router = APIRouter(prefix="/api/v2", tags=["chat"])


@router.post("/chat")
async def process_chat(
        request_body: RequestBody,
        request: Request,
        chat_orchestrator=Depends(get_chat_orchestrator),
        session_id: str = Header(None, alias="X-Session-ID"),
        include_sources: bool = Query(False, description="Include document sources in streaming output"),
        db: Session = Depends(get_db),
) -> StreamingResponse:
    return await chat_orchestrator.process_chat_message(
        request_body, session_id, request, db, include_sources=include_sources
    )


@router.get("/chat/sessions")
async def get_chat_sessions(
        db: Session = Depends(get_db),
        limit: int = Query(50, description="Maximum number of sessions to return"),
):
    try:
        # Use new ChatDatabaseOperations method
        from app.application.services.chat_database_operations import (
            get_user_sessions_quick,
        )

        sessions_data = get_user_sessions_quick(limit)
        return {"sessions": sessions_data}
    except Exception as e:
        logger.error(f"Failed to retrieve chat sessions: {str(e)}")
        return JSONResponse(content={"error": "Failed to retrieve chat sessions"}, status_code=500)


@router.get("/chat/sessions/{session_id}")
async def get_session_messages(session_id: str, db: Session = Depends(get_db)):
    try:
        # Get session info using new ChatDatabaseOperations
        session_info = get_session_info_quick(session_id)
        if not session_info:
            raise HTTPException(status_code=404, detail="Session not found")

        # Get messages using new ChatDatabaseOperations
        # Exclude sources when loading historical messages (like the old implementation)
        messages = ChatDatabaseOperations.get_recent_messages(
            session_id, limit=1000, include_sources=False
        )  # Get all messages without sources

        return {
            "session_id": session_info["session_id"],
            "title": session_info["title"],
            "persona": session_info["persona"],
            "created_at": session_info["created_at"].isoformat(),
            "updated_at": session_info.get(
                "updated_at", session_info["created_at"]
            ).isoformat(),
            "messages": messages,  # ChatDatabaseOperations already formats messages correctly
        }
    except HTTPException:
        raise
    except Exception:
        return JSONResponse(content={"error": "Failed to retrieve session messages"}, status_code=500)


@router.put("/chat/sessions/{session_id}/title")
async def update_session_title(session_id: str, request: UpdateTitleRequest, db: Session = Depends(get_db)):
    logger.info("Updating title for session %s to: '%s'", session_id, request.title)
    try:
        # Update title using new ChatDatabaseOperations
        # This function now returns True if successful, False if session not found
        success = ChatDatabaseOperations.update_session_title(session_id, request.title)

        if not success:
            raise HTTPException(status_code=404, detail="Session not found")

        # Get updated session info
        updated_session_info = get_session_info_quick(session_id)
        return {
            "session_id": updated_session_info["session_id"],
            "title": updated_session_info["title"],
            "updated_at": updated_session_info.get(
                "updated_at", updated_session_info["created_at"]
            ).isoformat(),
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error updating session title for %s: %s", session_id, str(e))
        return JSONResponse(content={"error": "Failed to update session title"}, status_code=500)


@router.delete("/chat/sessions/{session_id}")
async def delete_chat_session(session_id: str, db: Session = Depends(get_db)):
    logger.info("Attempting to delete session: %s", session_id)
    try:
        # Check if session exists first
        session_info = get_session_info_quick(session_id)
        if not session_info:
            raise HTTPException(status_code=404, detail="Session not found")

        # Delete session using new ChatDatabaseOperations
        success = delete_session(session_id)
        if not success:
            raise HTTPException(status_code=404, detail="Session not found")

        return {"message": "Session deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error deleting session %s: %s", session_id, str(e))
        return JSONResponse(content={"error": "Failed to delete session"}, status_code=500)
