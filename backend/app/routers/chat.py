import asyncio
import json
import logging
import uuid

from fastapi import APIRouter, Query, Depends, Header
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.dependencies import get_personas_service, get_openai_service, get_rag_service
from app.models.chat import RequestBody
from app.models.database import get_db
from app.services.chat_history_service import ChatHistoryService
from app.services.openai_service import OpenAIService
from app.services.personas_service import PersonasService
from app.services.rag_service import RAGService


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
        system_prompt: str,
        persona: str = 'elev'
) -> tuple:
    """Handle RAG logic and return enhanced prompt and sources.
    
    Returns:
        tuple: (system_prompt, sources) or (None, context_data) if no context found
        Raises: Exception if critical RAG error should return 500
    """
    if not use_rag:
        logging.debug(f"🔍 RAG disabled, using default system prompt for session {session_id}")
        return system_prompt, []

    logging.info(f"🔍 Starting RAG processing for session {session_id} query: '{user_query[:100]}{'...' if len(user_query) > 100 else ''}'")

    try:
        # Try conversation-aware RAG first
        try:
            logging.debug(f"🔍 Extracting conversation history for session {session_id}")
            conversation_messages, previous_sources = _extract_conversation_history(chat_history, session_id)

            logging.debug(f"🔍 Calling conversation-aware RAG with {len(conversation_messages)} messages and {len(previous_sources)} previous sources")
            context_data = await rag_service.enhance_prompt_with_conversation_context(
                user_query, conversation_messages, previous_sources, persona
            )

            # Handle no-context response
            if _should_return_no_context(context_data):
                logging.info(f"🔍 No relevant context found for query, returning no-context response")
                return None, context_data

            if context_data["has_context"] or context_data.get("allow_conversation", False):
                enhanced_prompt = rag_service.format_conversation_prompt(
                    system_prompt, context_data, conversation_messages
                )
                sources = context_data.get("sources", [])
                logging.info(f"🔍 Enhanced prompt with conversation context - Sources: {len(sources)}, Allow conversation: {context_data.get('allow_conversation', False)}")
                return enhanced_prompt, sources

        except Exception as conv_error:
            logging.warning(f"🔍 Conversation-aware RAG failed, falling back to simple RAG: {str(conv_error)}")
            try:
                return await _fallback_to_simple_rag(rag_service, user_query, system_prompt, persona)
            except Exception as fallback_error:
                logging.error(f"🔍 Both conversation and fallback RAG failed: {str(fallback_error)}")
                raise Exception(f"RAG service unavailable: {str(fallback_error)}")

    except Exception as e:
        logging.error(f"🔍 Critical error in RAG processing for session {session_id}: {str(e)}")
        raise  # Re-raise for 500 status code handling

    logging.debug(f"🔍 No context enhancement applied, using default system prompt")
    return system_prompt, []


def _extract_conversation_history(chat_history: ChatHistoryService, session_id: str) -> tuple:
    """Extract conversation messages and sources from chat history."""
    previous_messages = chat_history.get_session_messages(session_id)
    conversation_messages = []
    previous_sources = []
    
    logging.debug(f"🔍 Extracting conversation history: found {len(previous_messages)} total messages")

    for msg in previous_messages[-10:]:  # Last 10 messages for context
        conversation_messages.append({"role": msg.role, "content": msg.content})

        if msg.role == "assistant" and hasattr(msg, 'sources') and msg.sources:
            try:
                parsed_sources = json.loads(msg.sources) if isinstance(msg.sources, str) else msg.sources
                previous_sources.extend(parsed_sources)
                logging.debug(f"🔍 Extracted {len(parsed_sources)} sources from assistant message")
            except (json.JSONDecodeError, TypeError) as e:
                logging.debug(f"🔍 Failed to parse sources from message: {str(e)}")
                pass
    
    logging.debug(f"🔍 Conversation history extracted: {len(conversation_messages)} messages, {len(previous_sources)} total sources")
    return conversation_messages, previous_sources


def _should_return_no_context(context_data: dict) -> bool:
    """Check if we should return a no-context response."""
    return (not context_data["has_context"] and
            not context_data.get("allow_conversation", False) and
            context_data.get("no_context_message"))


async def _fallback_to_simple_rag(rag_service: RAGService, user_query: str, system_prompt: str, persona: str = 'elev') -> tuple:
    """Fallback to simple RAG when conversation-aware RAG fails."""
    logging.debug(f"🔍 Trying fallback simple RAG for query: '{user_query[:100]}{'...' if len(user_query) > 100 else ''}'")
    
    context_data = await rag_service.enhance_prompt_with_context(user_query, persona)

    if not context_data["has_context"]:
        logging.info(f"🔍 Simple RAG also found no context, returning no-context response")
        return None, context_data

    enhanced_prompt = rag_service.format_enhanced_prompt(system_prompt, context_data)
    sources = context_data["sources"]
    logging.info(f"🔍 Fallback RAG successful: enhanced prompt with {len(sources)} document sources")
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
    chunk_count = 0
    
    logging.info(f"🌊 Starting streaming response for session {session_id} with {len(sources)} sources")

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
                chunk_count += 1
                yield f"data: {json.dumps({'text': text_chunk})}\n\n"
                await asyncio.sleep(0.01)

        logging.info(f"🌊 Streaming completed for session {session_id}: {chunk_count} chunks, {len(full_response)} chars")
        
        # Save complete response to database
        sources_for_db = _prepare_sources_for_db(sources)
        chat_history.add_message(session_id, "assistant", full_response, sources_for_db)
        logging.debug(f"🌊 Assistant response saved to database for session {session_id}")

        # Send completion signal with sources
        completion_data = {'text': '', 'done': True}
        if sources:
            completion_data['sources'] = sources
            logging.debug(f"🌊 Sending {len(sources)} sources with completion signal")
        yield f"data: {json.dumps(completion_data)}\n\n"

    except Exception as ex:
        logging.error(f"❌ Error in streaming for session {session_id}: {str(ex)}")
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

    logging.info(f"💬 Processing chat message - Session: {final_session_id}, Persona: {persona}, RAG: {use_rag}")
    logging.debug(f"💬 User query: '{user_query[:100]}{'...' if len(user_query) > 100 else ''}'")

    # Initialize services
    chat_history = ChatHistoryService(db)
    session = chat_history.get_or_create_session(final_session_id, persona)
    logging.debug(f"💬 Session created/retrieved: {session.session_id} (title: '{session.title}')")
    
    chat_history.add_message(final_session_id, "user", user_query)
    logging.debug(f"💬 User message saved to database")

    # Get system prompt and model parameters
    system_prompt = personas_service.get_system_prompt(persona)
    model_params = personas_service.get_model_parameters(persona)
    logging.debug(f"💬 Model params: max_tokens={model_params['max_tokens']}, temperature={model_params['temperature']}")

    # Handle RAG logic
    try:
        rag_result = await _handle_rag_logic(
            use_rag, rag_service, chat_history, final_session_id, user_query, system_prompt, persona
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
    logging.info(f"📋 Getting chat sessions with limit: {limit}")
    try:
        chat_history = ChatHistoryService(db)
        sessions = chat_history.get_user_sessions(limit)

        logging.info(f"📋 Found {len(sessions)} active sessions in database")

        sessions_data = []
        for session in sessions:
            summary = chat_history.get_session_summary(session.session_id)
            if summary:
                sessions_data.append(summary)
                logging.debug(
                    f"📋 Session {session.session_id}: '{summary['title']}' ({summary['message_count']} messages)")

        logging.info(f"📋 Returning {len(sessions_data)} session summaries")
        return {"sessions": sessions_data}
    except Exception as e:
        logging.error(f"❌ Error getting chat sessions: {str(e)}")
        return JSONResponse(content={"error": "Failed to retrieve chat sessions"}, status_code=500)


@router.get("/chat/sessions/{session_id}")
async def get_session_messages(session_id: str, db: Session = Depends(get_db)):
    """Get all messages for a specific chat session."""
    logging.info(f"📝 Getting messages for session: {session_id}")
    
    try:
        chat_history = ChatHistoryService(db)
        session = chat_history.get_session(session_id)

        if not session:
            logging.warning(f"⚠️ Session {session_id} not found")
            return JSONResponse(content={"error": "Session not found"}, status_code=404)

        messages = chat_history.get_session_messages(session_id)
        formatted_messages = chat_history.format_messages_for_api(messages)
        
        logging.info(f"📝 Retrieved {len(messages)} messages for session {session_id} ('{session.title}')")
        
        # Log message breakdown for debugging
        user_messages = sum(1 for msg in messages if msg.role == 'user')
        assistant_messages = sum(1 for msg in messages if msg.role == 'assistant')
        logging.debug(f"📝 Message breakdown: {user_messages} user, {assistant_messages} assistant")

        return {
            "session_id": session.session_id,
            "title": session.title,
            "persona": session.persona,
            "created_at": session.created_at.isoformat(),
            "updated_at": session.updated_at.isoformat(),
            "messages": formatted_messages
        }
    except Exception as e:
        logging.error(f"❌ Error getting session messages for {session_id}: {str(e)}")
        return JSONResponse(content={"error": "Failed to retrieve session messages"}, status_code=500)


@router.put("/chat/sessions/{session_id}/title")
async def update_session_title(session_id: str, request: UpdateTitleRequest, db: Session = Depends(get_db)):
    """Update the title of a chat session."""
    logging.info(f"✏️ Updating title for session {session_id} to: '{request.title}'")
    try:
        chat_history = ChatHistoryService(db)
        updated_session = chat_history.update_session_title(session_id, request.title)

        if not updated_session:
            logging.warning(f"⚠️ Session {session_id} not found for title update")
            return JSONResponse(content={"error": "Session not found"}, status_code=404)

        logging.info(f"✅ Successfully updated session {session_id} title to: '{updated_session.title}'")
        return {
            "session_id": updated_session.session_id,
            "title": updated_session.title,
            "updated_at": updated_session.updated_at.isoformat()
        }
    except Exception as e:
        logging.error(f"❌ Error updating session title for {session_id}: {str(e)}")
        return JSONResponse(content={"error": "Failed to update session title"}, status_code=500)


@router.delete("/chat/sessions/{session_id}")
async def delete_chat_session(session_id: str, db: Session = Depends(get_db)):
    """Delete a chat session (soft delete)."""
    logging.info(f"🗑️ Attempting to delete session: {session_id}")
    try:
        chat_history = ChatHistoryService(db)
        success = chat_history.delete_session(session_id)

        if not success:
            logging.warning(f"⚠️ Session {session_id} not found for deletion")
            return JSONResponse(content={"error": "Session not found"}, status_code=404)

        logging.info(f"✅ Successfully deleted (soft) session: {session_id}")
        return {"message": "Session deleted successfully"}
    except Exception as e:
        logging.error(f"❌ Error deleting session {session_id}: {str(e)}")
        return JSONResponse(content={"error": "Failed to delete session"}, status_code=500)
