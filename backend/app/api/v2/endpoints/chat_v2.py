from fastapi import APIRouter, Depends, Header, Request, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.domain.entities.chat_entities import RequestBody
from app.domain.entities.database import get_db
from app.application.services.v2.chat_orchestrator_v2 import ChatOrchestratorV2
from app.core.dependencies_v2 import get_chat_orchestrator_v2


router = APIRouter(tags=["chat-v2"])

@router.post("/chat")
async def process_chat_v2(
    request_body: RequestBody,
    request: Request,
    chat_orchestrator: ChatOrchestratorV2 = Depends(get_chat_orchestrator_v2),
    session_id: str = Header(None, alias="session_id"),
    include_sources: bool = Query(False, description="Include document sources in streaming output"),
    db: Session = Depends(get_db)
) -> StreamingResponse:
    """
    Process chat message with V2 orchestrator
    """
    return await chat_orchestrator.process_chat_message(
        request_body, session_id, request, db, include_sources=include_sources
    )