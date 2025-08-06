import asyncio
import json
import logging
import uuid

from fastapi import APIRouter, Query, Depends, Header
from fastapi.responses import StreamingResponse, JSONResponse
from sqlalchemy.orm import Session

from app.dependencies import get_personas_service, get_openai_service, get_rag_service
from app.models.chat import RequestBody
from app.models.database import get_db
from app.services.chat_history_service import ChatHistoryService
from app.services.openai_service import OpenAIService
from app.services.personas_service import PersonasService
from app.services.rag_service import RAGService
from pydantic import BaseModel


class UpdateTitleRequest(BaseModel):
    title: str

router = APIRouter(tags=["chat"])


# ===== HELPER FUNCTIONS =====

async def _handle_rag_logic(
        use_rag: bool,
        rag_service: RAGService,
        chat_history: ChatHistoryService,
        session_id: str,
        user_query: str,
        system_prompt: str
) -> tuple:
    """Handle RAG logic and return enhanced prompt and sources.
    
    Returns:
        tuple: (system_prompt, sources) or (None, context_data) if no context found
        Raises: Exception if critical RAG error should return 500
    """
    if not use_rag:
        return system_prompt, []

    try:
        # Try conversation-aware RAG first
        try:
            conversation_messages, previous_sources = _extract_conversation_history(chat_history, session_id)

            context_data = await rag_service.enhance_prompt_with_conversation_context(
                user_query, conversation_messages, previous_sources
            )

            # Handle no-context response
            if _should_return_no_context(context_data):
                return None, context_data

            if context_data["has_context"] or context_data.get("allow_conversation", False):
                enhanced_prompt = rag_service.format_conversation_prompt(
                    system_prompt, context_data, conversation_messages
                )
                sources = context_data.get("sources", [])
                logging.info(f"Enhanced prompt with context - Sources: {len(sources)}")
                return enhanced_prompt, sources

        except Exception as conv_error:
            logging.warning(f"Conversation-aware RAG failed, falling back to simple RAG: {str(conv_error)}")
            try:
                return await _fallback_to_simple_rag(rag_service, user_query, system_prompt)
            except Exception as fallback_error:
                logging.error(f"Both conversation and fallback RAG failed: {str(fallback_error)}")
                raise Exception(f"RAG service unavailable: {str(fallback_error)}")

    except Exception as e:
        logging.error(f"Critical error in RAG processing: {str(e)}")
        raise  # Re-raise for 500 status code handling

    return system_prompt, []


def _extract_conversation_history(chat_history: ChatHistoryService, session_id: str) -> tuple:
    """Extract conversation messages and sources from chat history."""
    previous_messages = chat_history.get_session_messages(session_id)
    conversation_messages = []
    previous_sources = []

    for msg in previous_messages[-10:]:  # Last 10 messages for context
        conversation_messages.append({"role": msg.role, "content": msg.content})

        if msg.role == "assistant" and hasattr(msg, 'sources') and msg.sources:
            try:
                parsed_sources = json.loads(msg.sources) if isinstance(msg.sources, str) else msg.sources
                previous_sources.extend(parsed_sources)
            except (json.JSONDecodeError, TypeError):
                pass

    return conversation_messages, previous_sources


def _should_return_no_context(context_data: dict) -> bool:
    """Check if we should return a no-context response."""
    return (not context_data["has_context"] and
            not context_data.get("allow_conversation", False) and
            context_data.get("no_context_message"))


async def _fallback_to_simple_rag(rag_service: RAGService, user_query: str, system_prompt: str) -> tuple:
    """Fallback to simple RAG when conversation-aware RAG fails."""
    context_data = await rag_service.enhance_prompt_with_context(user_query)

    if not context_data["has_context"]:
        return None, context_data

    enhanced_prompt = rag_service.format_enhanced_prompt(system_prompt, context_data)
    sources = context_data["sources"]
    logging.info(f"Enhanced prompt with {len(sources)} document sources")
    return enhanced_prompt, sources


def _create_no_context_response(response_content: str, session_id: str, persona: str) -> StreamingResponse:
    """Create a streaming response for no-context scenarios."""

    async def no_context_generator():
        yield f"data: {json.dumps({'text': response_content})}\n\n"
        yield f"data: {json.dumps({'text': '', 'done': True, 'has_context': False})}\n\n"

    return StreamingResponse(
        no_context_generator(),
        media_type="text/event-stream",
        headers=_get_streaming_headers(session_id, persona)
    )


def _prepare_sources_for_db(sources: list) -> list:
    """Prepare sources data for database storage."""
    if not sources:
        return None

    sources_for_db = []
    for src in sources:
        if isinstance(src, dict):
            content = src.get("content", "")
            if len(content) > 200:
                content = content[:200] + "..."
            sources_for_db.append({
                "filename": src.get("filename", ""),
                "content": content
            })
        else:
            # Legacy format with just filename strings
            sources_for_db.append({
                "filename": str(src),
                "content": ""
            })
    return sources_for_db


def _get_streaming_headers(session_id: str, persona: str) -> dict:
    """Get standard headers for streaming responses."""
    return {
        'Cache-Control': 'no-cache',
        'Connection': 'keep-alive',
        'X-Session-ID': str(session_id),
        'X-Persona': str(persona)
    }


async def _create_streaming_generator(
        openai_service: OpenAIService,
        chat_history: ChatHistoryService,
        request_body: RequestBody,
        system_prompt: str,
        model_params: dict,
        sources: list,
        session_id: str
):
    """Create the streaming response generator."""
    full_response = ""

    try:
        # Stream chat completion
        async for text_chunk in openai_service.stream_chat_completion(
                messages=[
                    {"role": "system", "content": system_prompt},
                    *[{"role": msg.role, "content": msg.content} for msg in request_body.messages]
                ],
                max_tokens=model_params["max_tokens"],
                temperature=model_params["temperature"]
        ):
            if text_chunk:
                full_response += text_chunk
                yield f"data: {json.dumps({'text': text_chunk})}\n\n"
                await asyncio.sleep(0.01)

        # Save complete response to database
        sources_for_db = _prepare_sources_for_db(sources)
        chat_history.add_message(session_id, "assistant", full_response, sources_for_db)

        # Send completion signal with sources
        completion_data = {'text': '', 'done': True}
        if sources:
            completion_data['sources'] = sources
        yield f"data: {json.dumps(completion_data)}\n\n"

    except Exception as ex:
        logging.error(f"Error in streaming: {str(ex)}")
        error_response = f"Error in streaming response: {str(ex)}"
        chat_history.add_message(session_id, "assistant", error_response)
        yield f"data: {json.dumps({'error': str(ex), 'done': True})}\n\n"


# ===== MAIN ENDPOINTS =====

@router.post("/chat")
async def process_chat_message(
        request_body: RequestBody,
        db: Session = Depends(get_db),
        rag_service: RAGService = Depends(get_rag_service),
        openai_service: OpenAIService = Depends(get_openai_service),
        personas_service: PersonasService = Depends(get_personas_service),
        use_rag: bool = Query(True, description="Whether to use RAG"),
        session_id: str = Header(None, alias="session_id")
):
    """
    Process a chat message with streaming response.
    
    This endpoint handles:
    1. Input validation
    2. Session management  
    3. RAG enhancement (optional)
    4. OpenAI streaming
    5. Response persistence
    """
    # Validate input
    if not request_body.messages:
        return JSONResponse(content={"error": "No messages provided"}, status_code=400)

    # Initialize variables
    final_session_id = session_id or str(uuid.uuid4())
    persona = request_body.persona
    user_query = request_body.messages[-1].content

    logging.info(f"Session ID: {final_session_id}, Persona: {persona}, User Query: {user_query}")

    # Initialize services
    chat_history = ChatHistoryService(db)
    chat_history.get_or_create_session(final_session_id, persona)
    chat_history.add_message(final_session_id, "user", user_query)

    # Get system prompt and model parameters
    system_prompt = personas_service.get_system_prompt(persona)
    model_params = personas_service.get_model_parameters(persona)

    # Handle RAG logic
    try:
        rag_result = await _handle_rag_logic(
            use_rag, rag_service, chat_history, final_session_id, user_query, system_prompt
        )

        # Check if no context was found
        if rag_result[0] is None:
            context_data = rag_result[1]
            response_content = context_data["no_context_message"]
            chat_history.add_message(final_session_id, "assistant", response_content)
            return _create_no_context_response(response_content, final_session_id, persona)

        enhanced_prompt, sources = rag_result
    except Exception as rag_error:
        logging.error(f"Critical RAG error: {str(rag_error)}")
        error_message = "A apărut o eroare în procesarea întrebării. Vă rugăm să încercați din nou."
        return JSONResponse(
            content={
                "response": error_message,
                "error": str(rag_error)
            },
            status_code=500
        )

    # Create streaming response
    return StreamingResponse(
        _create_streaming_generator(
            openai_service, chat_history, request_body, enhanced_prompt,
            model_params, sources, final_session_id
        ),
        media_type="text/event-stream",
        headers=_get_streaming_headers(final_session_id, persona)
    )


@router.get("/chat/sessions")
async def get_chat_sessions(
        db: Session = Depends(get_db),
        limit: int = Query(50, description="Maximum number of sessions to return")
):
    """Get all chat sessions for the user."""
    try:
        chat_history = ChatHistoryService(db)
        sessions = chat_history.get_user_sessions(limit)

        sessions_data = []
        for session in sessions:
            summary = chat_history.get_session_summary(session.session_id)
            if summary:
                sessions_data.append(summary)

        return {"sessions": sessions_data}
    except Exception as e:
        logging.error(f"Error getting chat sessions: {str(e)}")
        return JSONResponse(content={"error": "Failed to retrieve chat sessions"}, status_code=500)


@router.get("/chat/sessions/{session_id}")
async def get_session_messages(session_id: str, db: Session = Depends(get_db)):
    """Get all messages for a specific chat session."""
    try:
        chat_history = ChatHistoryService(db)
        session = chat_history.get_session(session_id)

        if not session:
            return JSONResponse(content={"error": "Session not found"}, status_code=404)

        messages = chat_history.get_session_messages(session_id)
        formatted_messages = chat_history.format_messages_for_api(messages)

        return {
            "session_id": session.session_id,
            "title": session.title,
            "persona": session.persona,
            "created_at": session.created_at.isoformat(),
            "updated_at": session.updated_at.isoformat(),
            "messages": formatted_messages
        }
    except Exception as e:
        logging.error(f"Error getting session messages: {str(e)}")
        return JSONResponse(content={"error": "Failed to retrieve session messages"}, status_code=500)


@router.put("/chat/sessions/{session_id}/title")
async def update_session_title(session_id: str, request: UpdateTitleRequest, db: Session = Depends(get_db)):
    """Update the title of a chat session."""
    try:
        chat_history = ChatHistoryService(db)
        updated_session = chat_history.update_session_title(session_id, request.title)

        if not updated_session:
            return JSONResponse(content={"error": "Session not found"}, status_code=404)

        return {
            "session_id": updated_session.session_id,
            "title": updated_session.title,
            "updated_at": updated_session.updated_at.isoformat()
        }
    except Exception as e:
        logging.error(f"Error updating session title: {str(e)}")
        return JSONResponse(content={"error": "Failed to update session title"}, status_code=500)


@router.delete("/chat/sessions/{session_id}")
async def delete_chat_session(session_id: str, db: Session = Depends(get_db)):
    """Delete a chat session (soft delete)."""
    try:
        chat_history = ChatHistoryService(db)
        success = chat_history.delete_session(session_id)

        if not success:
            return JSONResponse(content={"error": "Session not found"}, status_code=404)

        return {"message": "Session deleted successfully"}
    except Exception as e:
        logging.error(f"Error deleting session: {str(e)}")
        return JSONResponse(content={"error": "Failed to delete session"}, status_code=500)
