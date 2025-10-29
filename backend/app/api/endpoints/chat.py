import logging

from fastapi import APIRouter, Depends, Header, Request, Query, HTTPException
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.dependencies import get_chat_orchestrator
from app.domain.entities.chat_entities import RequestBody
from app.domain.entities.database import get_db
from app.infrastructure.database.chat_history_service import ChatHistoryService

logger = logging.getLogger(__name__)


class UpdateTitleRequest(BaseModel):
    title: str


router = APIRouter(tags=["chat"])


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
        chat_history = ChatHistoryService(db)
        # Use optimized query that gets all data in a single database call
        sessions_data = chat_history.get_user_sessions_with_counts(limit)
        return {"sessions": sessions_data}
    except Exception as e:
        logger.error(f"Failed to retrieve chat sessions: {str(e)}")
        return JSONResponse(content={"error": "Failed to retrieve chat sessions"}, status_code=500)


@router.get("/chat/sessions/{session_id}")
async def get_session_messages(session_id: str, db: Session = Depends(get_db)):
    try:
        chat_history = ChatHistoryService(db)
        session = chat_history.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        messages = chat_history.get_session_messages(session_id)
        formatted_messages = chat_history.format_messages_for_api(messages, include_sources=False)
        return {
            "session_id": session.session_id,
            "title": session.title,
            "persona": session.persona,
            "created_at": session.created_at.isoformat(),
            "updated_at": session.updated_at.isoformat(),
            "messages": formatted_messages,
        }
    except HTTPException:
        raise
    except Exception:
        return JSONResponse(content={"error": "Failed to retrieve session messages"}, status_code=500)


@router.put("/chat/sessions/{session_id}/title")
async def update_session_title(session_id: str, request: UpdateTitleRequest, db: Session = Depends(get_db)):
    logger.info("Updating title for session %s to: '%s'", session_id, request.title)
    try:
        chat_history = ChatHistoryService(db)
        updated_session = chat_history.update_session_title(session_id, request.title)
        if not updated_session:
            raise HTTPException(status_code=404, detail="Session not found")
        return {
            "session_id": updated_session.session_id,
            "title": updated_session.title,
            "updated_at": updated_session.updated_at.isoformat(),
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
        chat_history = ChatHistoryService(db)
        success = chat_history.delete_session(session_id)
        if not success:
            raise HTTPException(status_code=404, detail="Session not found")
        return {"message": "Session deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error deleting session %s: %s", session_id, str(e))
        return JSONResponse(content={"error": "Failed to delete session"}, status_code=500)
