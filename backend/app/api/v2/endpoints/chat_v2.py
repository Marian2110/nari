from fastapi import APIRouter, Depends, Header, Request, Query
from fastapi.responses import StreamingResponse, JSONResponse
from sqlalchemy.orm import Session

from app.domain.entities.chat_entities import RequestBody
from app.domain.entities.database import get_db
from app.infrastructure.database.chat_history_service import ChatHistoryService
from app.application.services.v2.chat_orchestrator_v2 import ChatOrchestratorV2
from app.core.dependencies_v2 import get_chat_orchestrator_v2


router = APIRouter(tags=["chat-v2"])

@router.post("/chat")
async def process_chat_v2(
    request_body: RequestBody,
    request: Request,
    chat_orchestrator: ChatOrchestratorV2 = Depends(get_chat_orchestrator_v2),
    session_id: str = Header(None, alias="X-Session-ID"),
    include_sources: bool = Query(False, description="Include document sources in streaming output"),
    db: Session = Depends(get_db)
) -> StreamingResponse:
    """
    Process chat message with V2 orchestrator
    """
    return await chat_orchestrator.process_chat_message(
        request_body, session_id, request, db, include_sources=include_sources
    )


@router.get("/chat/sessions")
async def get_chat_sessions_v2(
    db: Session = Depends(get_db),
    limit: int = Query(50, description="Maximum number of sessions to return")
):
    """V2: Get chat sessions (same as v1, sources never included here)."""
    try:
        chat_history = ChatHistoryService(db)
        sessions = chat_history.get_user_sessions(limit)
        sessions_data = []
        for session in sessions:
            summary = chat_history.get_session_summary(session.session_id)
            if summary:
                sessions_data.append(summary)
        return {"sessions": sessions_data}
    except Exception:
        return JSONResponse(content={"error": "Failed to retrieve chat sessions"}, status_code=500)


@router.get("/chat/sessions/{session_id}")
async def get_session_messages_v2(session_id: str, db: Session = Depends(get_db)):
    """V2: Get session messages WITHOUT sources (even if stored in DB)."""
    try:
        chat_history = ChatHistoryService(db)
        session = chat_history.get_session(session_id)
        if not session:
            return JSONResponse(content={"error": "Session not found"}, status_code=404)
        messages = chat_history.get_session_messages(session_id)
        formatted_messages = chat_history.format_messages_for_api(messages, include_sources=False)
        return {
            "session_id": session.session_id,
            "title": session.title,
            "persona": session.persona,
            "created_at": session.created_at.isoformat(),
            "updated_at": session.updated_at.isoformat(),
            "messages": formatted_messages
        }
    except Exception:
        return JSONResponse(content={"error": "Failed to retrieve session messages"}, status_code=500)