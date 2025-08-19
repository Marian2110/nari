import asyncio
import json
import logging
import uuid

from fastapi import APIRouter, Query, Depends, Header, Request
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.dependencies import get_personas_service, get_openai_service, get_rag_service
from app.domain.entities.chat import RequestBody
from app.domain.entities.database import get_db
from app.infrastructure.database.chat_history_service import ChatHistoryService
from app.application.services.llm.openai_service import OpenAIService
from app.application.services.personas_service import PersonasService
from app.application.services.rag_service import RAGService

logger = logging.getLogger(__name__)


class UpdateTitleRequest(BaseModel):
    title: str


router = APIRouter(tags=["chat"])


# ===== HELPER FUNCTIONS =====

async def _handle_rag_logic(
        rag_service: RAGService,
        chat_history: ChatHistoryService,
        session_id: str,
        user_query: str,
        system_prompt: str,
        persona: str = 'elev'
) -> tuple:
    """Handle RAG logic with chat history context + strict Vector Store responses.
    
    Returns:
        tuple: (enhanced_prompt, sources) - always includes chat history when available
        tuple: (None, context_data) - if no Vector Store context found
        Raises: Exception if critical RAG error should return 500
    """
    # ALWAYS extract conversation history for context
    conversation_messages, previous_sources = _extract_conversation_history(chat_history, session_id)
    is_new_conversation = len(conversation_messages) == 0
    
    logging.debug(f"🔍 Session {session_id}: {'New conversation' if is_new_conversation else f'Continuing conversation with {len(conversation_messages)} messages'}")
    
    logging.info(f"🔍 Starting RAG processing for session {session_id} query: '{user_query[:100]}{'...' if len(user_query) > 100 else ''}'")

    try:
        # Get Vector Store context - STRICT mode with conversation context for potential enhancement
        context_data = await rag_service.enhance_prompt_with_context(
            user_query, 
            persona, 
            recent_chat=conversation_messages, 
            last_citations=previous_sources
        )
        
        # STRICT MODE: Handle no-context response
        if _should_return_no_context(context_data):
            logging.info(f"🔍 No relevant context found in Vector Store, returning no-context response (STRICT MODE)")
            # For no-context, we still want to include chat history in the response
            if not is_new_conversation:
                # Add conversational context to the no-context response
                context_data["conversation_messages"] = conversation_messages
                context_data["has_conversation_context"] = True
            return None, context_data
        
        # STRICT MODE: Only proceed if we have actual context from Vector Store
        if context_data["has_context"]:
            # Add both Vector Store context AND chat history
            base_enhanced_prompt = rag_service.format_enhanced_prompt(system_prompt, context_data)
            final_prompt = _add_conversation_context(base_enhanced_prompt, conversation_messages)
            
            sources = context_data.get("sources", [])
            logging.info(f"🔍 Enhanced prompt with Vector Store context + chat history - Sources: {len(sources)}, Messages: {len(conversation_messages)}")
            return final_prompt, sources
            
    except Exception as e:
        logging.error(f"🔍 Critical error in RAG processing for session {session_id}: {str(e)}")
        raise  # Re-raise for 500 status code handling

    # Fallback - should not reach here
    logging.debug(f"🔍 Fallback: using default system prompt with chat history")
    enhanced_prompt = _add_conversation_context(system_prompt, conversation_messages)
    return enhanced_prompt, []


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
    """Check if we should return a no-context response - STRICT MODE."""
    return (not context_data["has_context"] and
            context_data.get("no_context_message"))


def _add_conversation_context(base_prompt: str, conversation_messages: list) -> str:
    """Add conversation history to the system prompt for context.
    
    Args:
        base_prompt: The base system prompt (may already include Vector Store context)
        conversation_messages: List of previous conversation messages
    
    Returns:
        Enhanced prompt with conversation context
    """
    if not conversation_messages:
        return base_prompt
    
    # Prepare conversation history (limit to last 8 messages to avoid token overflow)
    recent_messages = conversation_messages[-8:]
    conversation_context = "\n".join([
        f"{msg['role'].upper()}: {msg['content']}"
        for msg in recent_messages
    ])
    
    # Add conversation context to the prompt
    enhanced_prompt = f"{base_prompt}\n\n" \
                      f"CONTEXT CONVERSAȚIONAL: Pentru consistență și continuitate, iată conversația anterioară:\n" \
                      f"{conversation_context}\n\n" \
                      f"Răspunde la întrebarea curentă ținând cont de fluxul conversației și de informațiile de mai sus."
    
    return enhanced_prompt


def _create_no_context_response(response_content: str, session_id: str, persona: str, context_data: dict = None) -> StreamingResponse:
    """Create a streaming response for no-context scenarios.
    
    Args:
        response_content: The no-context message to send
        session_id: Session ID for headers
        persona: Persona for headers  
        context_data: Optional context data that may include conversation messages
    """

    async def no_context_generator():
        # If we have conversation context, we might want to provide a more contextual response
        final_message = response_content
        
        # Check if this is a continuing conversation with context
        if context_data and context_data.get("has_conversation_context"):
            # For continuing conversations, we can be more conversational in the no-context response
            final_message = "Nu am găsit informații specifice în documentele mele pentru această întrebare, dar pot să continui conversația pe baza celor discutate anterior. Te rog să reformulezi întrebarea sau să încerci o altă întrebare legată de subiectele educaționale."
        
        yield f"data: {json.dumps({'text': final_message})}\n\n"
        yield f"data: {json.dumps({'text': '', 'done': True, 'has_context': False})}\n\n"

    return StreamingResponse(
        no_context_generator(),
        media_type="text/event-stream",
        headers=_get_streaming_headers(session_id, persona)
    )


def _prepare_sources_for_db(sources: list) -> list:
    """Prepare sources data for database storage.
    
    Now stores full content to avoid truncation issues when loading sessions.
    """
    if not sources:
        return None

    sources_for_db = []
    for src in sources:
        if isinstance(src, dict):
            # Store full content instead of truncating
            content = src.get("content", "")
            sources_for_db.append({
                "filename": src.get("filename", ""),
                "content": content,
                "score": src.get("score", 0.0)  # Include score if available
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
        session_id: str,
        request: Request
):
    """Create the streaming response generator with client disconnect detection and optimized chunking."""
    full_response = ""
    chunk_count = 0
    buffer = ""
    buffer_size = 10  # Buffer multiple small tokens for better streaming performance
    
    logger.debug(f"🌊 Starting optimized streaming response for session {session_id} with {len(sources)} sources")

    # Send sources early in the stream if available
    if sources:
        yield f"data: {json.dumps({'sources': sources})}\n\n"
        logging.debug(f"🌊 Sent {len(sources)} sources early in stream")

    try:
        async for text_chunk in openai_service.instance_stream_chat_completion(
                messages=[
                    {"role": "system", "content": system_prompt},
                    *[{"role": msg.role, "content": msg.content} for msg in request_body.messages]
                ],
                max_tokens=model_params["max_tokens"],
                temperature=model_params["temperature"]
        ):
            # Check if client disconnected
            if await request.is_disconnected():
                logging.info(f"🚫 Client disconnected for session {session_id}, stopping generation")
                # Save partial response with interrupted marker
                if full_response.strip():
                    interrupted_response = full_response + " (Răspuns întrerupt)"
                    sources_for_db = _prepare_sources_for_db(sources)
                    chat_history.add_message(session_id, "assistant", interrupted_response, sources_for_db)
                    logging.info(f"🚫 Saved interrupted response ({len(interrupted_response)} chars) for session {session_id}")
                break
                
            if text_chunk:
                full_response += text_chunk
                buffer += text_chunk
                chunk_count += 1
                
                # Send buffered content when buffer is full or on specific characters
                should_flush = (
                    len(buffer) >= buffer_size or  # Buffer is full
                    text_chunk.endswith((' ', '.', '!', '?', ',', ';', ':', '\n')) or  # Natural break points
                    chunk_count % 15 == 0  # Periodic flush to ensure responsiveness
                )
                
                if should_flush and buffer:
                    yield f"data: {json.dumps({'text': buffer})}\n\n"
                    buffer = ""
        
        # Flush any remaining buffer content
        if buffer:
            yield f"data: {json.dumps({'text': buffer})}\n\n"
            logger.debug(f"🌊 Flushed final buffer: {len(buffer)} chars")

        # Only save complete response if client didn't disconnect
        if not await request.is_disconnected():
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
        request: Request,
        db: Session = Depends(get_db),
        rag_service: RAGService = Depends(get_rag_service),
        openai_service: OpenAIService = Depends(get_openai_service),
        personas_service: PersonasService = Depends(get_personas_service),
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
    user_query = request_body.messages[-1].content

    # Initialize services
    chat_history = ChatHistoryService(db)
    
    # Check if session exists or needs persona from request body
    session = chat_history.get_session(final_session_id)
    if session:
        # Use existing session's persona
        persona = session.persona
        logging.info(f"💬 Processing chat message - Existing Session: {final_session_id}, Persona: {persona}")
    else:
        # New session - need persona from request body
        if not request_body.persona:
            return JSONResponse(
                content={"error": "Persona is required for new chat sessions. Please specify 'elev', 'profesor', or 'parinte'."},
                status_code=400
            )
        persona = request_body.persona
        session = chat_history.create_session(final_session_id, persona)
        logging.info(f"💬 Processing chat message - New Session: {final_session_id}, Persona: {persona}")
    
    logging.debug(f"💬 User query: '{user_query[:100]}{'...' if len(user_query) > 100 else ''}'")
    logging.debug(f"💬 Session: {session.session_id} (title: '{session.title}', persona: '{session.persona}')")
    
    chat_history.add_message(final_session_id, "user", user_query)
    logging.debug(f"💬 User message saved to database")

    # Get system prompt and model parameters
    system_prompt = personas_service.get_system_prompt(persona)
    model_params = personas_service.get_model_parameters(persona)
    logging.debug(f"💬 Model params: max_tokens={model_params['max_tokens']}, temperature={model_params['temperature']}")

    # Handle RAG logic with granular error handling
    try:
        rag_result = await _handle_rag_logic(
            rag_service, chat_history, final_session_id, user_query, system_prompt, persona
        )

        # Check if no context was found
        if rag_result[0] is None:
            context_data = rag_result[1]
    except VectorSearchError as e:
        logging.error(f"💭 Vector search failed: {str(e)}")
        raise HTTPException(
            status_code=503,
            detail="Vector search service temporarily unavailable"
        )
    except EmbeddingError as e:
        logging.error(f"💭 Embedding generation failed: {str(e)}")
        raise HTTPException(
            status_code=503,
            detail="Embedding service temporarily unavailable"
        )
    except OpenAIError as e:
        logging.error(f"💭 OpenAI API error: {str(e)}")
        raise HTTPException(
            status_code=503,
            detail="Language model service temporarily unavailable"
        )
    except Exception as e:
        logging.error(f"💭 Unexpected error in chat processing: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")

    # Check if we have no context
    if rag_result[0] is None:
        context_data = rag_result[1]
        response_content = context_data["no_context_message"]
        
        # Use different message for continuing conversations
        if context_data.get("has_conversation_context"):
            response_content = "Nu am găsit informații specifice în documentele mele pentru această întrebare, dar pot să continui conversația pe baza celor discutate anterior. Te rog să reformulezi întrebarea sau să încerci o altă întrebare legată de subiectele educaționale."
        
        chat_history.add_message(final_session_id, "assistant", response_content)
        return _create_no_context_response(response_content, final_session_id, persona, context_data)

    # If we have context, proceed with RAG
    try:
        enhanced_prompt, sources = rag_result
    except Exception as rag_error:
        logging.error(f"Critical RAG error: {str(rag_error)}")
        raise HTTPException(status_code=500, detail="Error processing RAG results")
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
            model_params, sources, final_session_id, request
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
