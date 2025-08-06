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

router = APIRouter(tags=["chat"])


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
    Endpoint for streaming chat completions using dependency injection.
    """
    final_session_id = session_id or str(uuid.uuid4())
    persona = request_body.persona

    if not request_body.messages:
        return JSONResponse(content={"error": "No messages provided"}, status_code=400)

    user_query = request_body.messages[-1].content
    logging.info(f"Session ID: {final_session_id}, Persona: {persona}, User Query: {user_query}")

    # Initialize chat history service
    chat_history = ChatHistoryService(db)

    # Ensure session exists
    chat_history.get_or_create_session(final_session_id, persona)

    # Save user message to database
    chat_history.add_message(final_session_id, "user", user_query)

    system_prompt = personas_service.get_system_prompt(persona)
    model_params = personas_service.get_model_parameters(persona)
    sources = []

    if use_rag:
        try:
            # Try conversation-aware RAG first
            try:
                # Get conversation history for context
                previous_messages = chat_history.get_session_messages(final_session_id)
                conversation_messages = []
                previous_sources = []
                
                # Convert to format expected by RAG service
                for msg in previous_messages[-10:]:  # Last 10 messages for context
                    conversation_messages.append({
                        "role": msg.role,
                        "content": msg.content
                    })
                    if msg.role == "assistant" and hasattr(msg, 'sources') and msg.sources:
                        try:
                            parsed_sources = json.loads(msg.sources) if isinstance(msg.sources, str) else msg.sources
                            previous_sources.extend(parsed_sources)
                        except (json.JSONDecodeError, TypeError):
                            pass
                
                # Use conversation-aware context enhancement
                context_data = await rag_service.enhance_prompt_with_conversation_context(
                    user_query, 
                    conversation_messages, 
                    previous_sources
                )

                # Handle no-context response only for first questions or when not allowing conversation
                if (not context_data["has_context"] and 
                    not context_data.get("allow_conversation", False) and
                    context_data.get("no_context_message")):
                    logging.info(f"No relevant context found for query: {user_query}")
                    response_content = context_data["no_context_message"]
                    chat_history.add_message(final_session_id, "assistant", response_content)
                    
                    # Return streaming response for consistency with frontend expectations
                    async def no_context_generator():
                        yield f"data: {json.dumps({'text': response_content})}\n\n"
                        yield f"data: {json.dumps({'text': '', 'done': True, 'has_context': False})}\n\n"
                    
                    return StreamingResponse(
                        no_context_generator(),
                        media_type="text/event-stream",
                        headers={
                            'Cache-Control': 'no-cache',
                            'Connection': 'keep-alive',
                            'X-Session-ID': str(final_session_id),
                            'X-Persona': str(persona)
                        }
                    )

                # Format appropriate prompt based on context
                if context_data["has_context"] or context_data.get("allow_conversation", False):
                    system_prompt = rag_service.format_conversation_prompt(
                        system_prompt, context_data, conversation_messages
                    )
                    sources = context_data.get("sources", [])
                    logging.info(f"Enhanced prompt with context - Sources: {len(sources)}, Allow conversation: {context_data.get('allow_conversation', False)}")
                    
            except Exception as conv_error:
                # Fallback to simple RAG if conversation-aware fails
                logging.warning(f"Conversation-aware RAG failed, falling back to simple RAG: {str(conv_error)}")
                context_data = await rag_service.enhance_prompt_with_context(user_query)

                if not context_data["has_context"]:
                    logging.info(f"No relevant context found for query: {user_query}")
                    response_content = context_data["no_context_message"]
                    chat_history.add_message(final_session_id, "assistant", response_content)
                    
                    # Return streaming response for consistency with frontend expectations
                    async def no_context_generator():
                        yield f"data: {json.dumps({'text': response_content})}\n\n"
                        yield f"data: {json.dumps({'text': '', 'done': True, 'has_context': False})}\n\n"
                    
                    return StreamingResponse(
                        no_context_generator(),
                        media_type="text/event-stream",
                        headers={
                            'Cache-Control': 'no-cache',
                            'Connection': 'keep-alive',
                            'X-Session-ID': str(final_session_id),
                            'X-Persona': str(persona)
                        }
                    )

                system_prompt = rag_service.format_enhanced_prompt(system_prompt, context_data)
                sources = context_data["sources"]
                logging.info(f"Enhanced prompt with {len(sources)} document sources")
        except Exception as e:
            logging.error(f"Error enhancing prompt with RAG: {str(e)}")
            error_response = "A apărut o eroare în procesarea întrebării. Te rugăm să încerci din nou."
            chat_history.add_message(final_session_id, "assistant", error_response)
            return JSONResponse(content={
                "response": error_response,
                "error": str(e)
            }, status_code=500)

    # Collect full response for saving to database
    full_response = ""

    async def event_generator():
        nonlocal full_response
        try:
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
            sources_for_db = None
            if sources:
                sources_for_db = []
                for src in sources:
                    if isinstance(src, dict):
                        # New format with dict structure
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

            chat_history.add_message(final_session_id, "assistant", full_response, sources_for_db)

            completion_data = {'text': '', 'done': True}
            if sources:
                completion_data['sources'] = sources
            yield f"data: {json.dumps(completion_data)}\n\n"
        except Exception as ex:
            logging.error(f"Error in streaming: {str(ex)}")
            error_response = f"Eroror in streaming response: {str(ex)}"
            chat_history.add_message(final_session_id, "assistant", error_response)
            yield f"data: {json.dumps({'error': str(ex), 'done': True})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            'Cache-Control': 'no-cache',
            'Connection': 'keep-alive',
            'X-Session-ID': str(final_session_id),
            'X-Persona': str(persona)
        }
    )


@router.get("/chat/sessions")
async def get_chat_sessions(db: Session = Depends(get_db),
                            limit: int = Query(50, description="Maximum number of sessions to return")):
    """
    Get all chat sessions for the user
    """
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
    """
    Get all messages for a specific chat session
    """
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
async def update_session_title(session_id: str, title: str, db: Session = Depends(get_db)):
    """
    Update the title of a chat session
    """
    try:
        chat_history = ChatHistoryService(db)
        updated_session = chat_history.update_session_title(session_id, title)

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
    """
    Delete a chat session (soft delete)
    """
    try:
        chat_history = ChatHistoryService(db)
        success = chat_history.delete_session(session_id)

        if not success:
            return JSONResponse(content={"error": "Session not found"}, status_code=404)

        return {"message": "Session deleted successfully"}
    except Exception as e:
        logging.error(f"Error deleting session: {str(e)}")
        return JSONResponse(content={"error": "Failed to delete session"}, status_code=500)
