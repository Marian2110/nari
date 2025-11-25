import asyncio
import json
import logging
import uuid

from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.application.services.language_detection import LanguageDetectionService
from app.application.services.llm.openai_service import OpenAIService
from app.application.services.personas_service import PersonasService
from app.application.services.rag_service import RAGService
from app.application.services.translation_service import AzureTranslationService
from app.domain.entities.chat_entities import RequestBody
from app.application.services.chat_database_operations import ChatDatabaseOperations

TEXT_EVENT_STREAM = "text/event-stream"

logger = logging.getLogger(__name__)


class ChatOrchestrator:
    """
    Main chat orchestrator (unified)
    """

    def __init__(self,
                 language_service: LanguageDetectionService,
                 translation_service: AzureTranslationService,
                 openai_service: OpenAIService,
                 personas_service: PersonasService,
                 rag_service: RAGService):
        self.language = language_service
        self.translation = translation_service
        self.openai = openai_service
        self.personas = personas_service
        self.rag = rag_service

    async def process_chat_message(self,
                                   request_body: RequestBody,
                                   session_id: str,
                                   request,
                                   db: Session,
                                   include_sources: bool = False) -> StreamingResponse:
        """
        Process a chat request end-to-end and stream the assistant response.

        Steps:
        1) Ensure session exists (create if missing)
        2) Detect language (fasttext)
        3) Retrieve/prepare context via RAG (query preprocessing + search)
        4) Build system prompt and stream completion via Azure OpenAI
        5) Persist messages and optional sources
        """

        user_query = request_body.messages[-1].content
        final_session_id = session_id or str(uuid.uuid4())

        logger.info(f"Chat: Processing query for session {final_session_id}")

        try:
            # Step 1: Run language detection
            detected_language = self._detect_language_sync(user_query)

            # Ensure session exists using efficient database operations
            session_info = ChatDatabaseOperations.ensure_session_exists(
                final_session_id, request_body.persona
            )

            logger.info(f"Chat: Starting pipeline, detected language: {detected_language}")

            # Step 2: Translation disabled by default (PRIMARY_LANGUAGE often 'ro')
            final_query = user_query

            # Step 3: Context retrieval using efficient database operations
            context_messages = ChatDatabaseOperations.get_recent_messages(
                final_session_id, limit=6
            )

            # Store context messages for use in streaming (temporary solution)
            self._temp_context_messages = context_messages

            # Step 4: RAG processing (using original query and context)and context)
            try:
                rag_result = self._simple_rag_processing(
                    final_query, session_info.get("persona", "elev"), context_messages
                )

                if rag_result['has_context']:
                    enhanced_prompt = self.rag.format_enhanced_prompt(
                        self.personas.get_system_prompt(session_info.get('persona', 'elev')),
                        rag_result['context_data']
                    )
                    sources = rag_result['sources']
                    logger.info(
                        f"Chat: RAG processing completed with context - {len(sources)} sources found"
                    )
                else:
                    enhanced_prompt = self.personas.get_system_prompt(session_info.get('persona', 'elev'))
                    sources = []
                    logger.info(
                        "Chat: RAG processing completed without context - using base system prompt"
                    )

            except Exception as e:
                logger.error(f"Chat: RAG processing failed: {str(e)}")
                enhanced_prompt = self.personas.get_system_prompt(session_info.get('persona', 'elev'))
                sources = []

            # Step 5: Create streaming response
            stream_sources = sources if include_sources else []

            return await self._create_streaming_response(
                enhanced_prompt,
                stream_sources,
                final_session_id,
                session_info.get("persona"),
                request_body,
                request,
                original_sources=sources,
            )

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Chat: Error processing chat: {str(e)}")
            return await self._create_error_response(
                "Internal server error", final_session_id, "elev"
            )

    def _detect_language_sync(self, text: str) -> str:
        """Synchronous language detection"""
        try:
            result = self.language.detect_primary_language(text)
            return result
        except Exception as e:
            logger.error(f"Chat: Language detection failed: {str(e)}")
            return "unknown"

    def _simple_rag_processing(
        self, query: str, persona: str, context_messages: list = None
    ):
        """Simplified RAG processing with conversation context"""
        try:
            # Pass context_messages for potential query reformulation
            context_data = self.rag.enhance_prompt_with_context(
                query, persona, context_messages
            )

            return {
                'has_context': context_data['has_context'],
                'sources': context_data.get('sources', []),
                'context_data': context_data
            }

        except Exception as e:
            logger.error(f"Chat: RAG processing error: {str(e)}")
            return {
                'has_context': False,
                'enhanced_prompt': None,
                'sources': []
            }

    async def _create_streaming_response(
        self,
        enhanced_prompt: str,
        sources: list,
        session_id: str,
        persona: str,
        request_body: RequestBody,
        request,
        original_sources: list | None = None,
    ):
        async def stream_generator():
            full_response = ""

            # Immediate status event
            yield f"data: {json.dumps({'status': 'processing'})}\n\n"

            # Stream sources immediately if available
            if sources:
                yield f"data: {json.dumps({'sources': sources})}\n\n"

            try:
                # Add user message using efficient database operations
                ChatDatabaseOperations.add_single_message(
                    session_id, "user", request_body.messages[-1].content
                )

                model_params = self.personas.get_model_parameters(persona)

                # Build complete conversation context: context_messages + current request messages
                messages_for_llm = []

                # Add conversation history (context_messages) excluding system messages
                if (
                    hasattr(self, "_temp_context_messages")
                    and self._temp_context_messages
                ):
                    for ctx_msg in self._temp_context_messages:
                        if (
                            ctx_msg.get("role") != "system"
                        ):  # Skip system messages from history
                            messages_for_llm.append(
                                {"role": ctx_msg["role"], "content": ctx_msg["content"]}
                            )

                # Add current request messages
                for msg in request_body.messages:
                    messages_for_llm.append({"role": msg.role, "content": msg.content})

                messages_to_send = [
                    {"role": "system", "content": enhanced_prompt},
                    *messages_for_llm
                ]

                streaming_failed = False
                streaming_error = None

                try:
                    async for text_chunk in self.openai.instance_stream_chat_completion(
                            messages=messages_to_send,
                            max_tokens=model_params["max_tokens"],
                            temperature=model_params["temperature"]
                    ):
                        if await request.is_disconnected():
                            break

                        if text_chunk:
                            full_response += text_chunk
                            yield f"data: {json.dumps({'text': text_chunk})}\n\n"

                except Exception as streaming_ex:
                    streaming_failed = True
                    streaming_error = streaming_ex

                # Persist assistant message if successful
                assistant_message_id = None
                if not streaming_failed and full_response and not await request.is_disconnected():
                    persist_sources = original_sources if original_sources is not None else sources
                    sources_for_db = self._prepare_sources_for_db(persist_sources)
                    # add_single_message returns the ID of the newly created message
                    assistant_message_id = ChatDatabaseOperations.add_single_message(
                        session_id, "assistant", full_response, sources_for_db
                    )
                    logger.info(
                        f"Chat: Response completed and saved - session {session_id}, message_id {assistant_message_id}, {len(full_response)} chars, {len(persist_sources)} sources"
                    )

                # Handle content filtering errors
                if streaming_failed and streaming_error:
                    error_str = str(streaming_error)
                    if "content_filter" in error_str and "ResponsibleAIPolicyViolation" in error_str:
                        logger.warning(f"Chat: Azure OpenAI content filter triggered for session {session_id}")
                        content_filter_info = None
                        try:
                            import re
                            filter_match = re.search(r"'content_filter_result': (\{[^}]*\})", error_str)
                            if filter_match:
                                filter_result = filter_match.group(1)
                                content_filter_info = {
                                    "type": "azure_content_filter",
                                    "reason": "Content blocked by Azure OpenAI content filtering",
                                    "details": filter_result,
                                    "error_message": str(streaming_error)
                                }
                        except Exception as extract_ex:
                            logger.error(f"Chat: Error extracting content filter info: {str(extract_ex)}")

                        if not content_filter_info:
                            content_filter_info = {
                                "type": "azure_content_filter",
                                "reason": "Content blocked by Azure OpenAI content filtering",
                                "error_message": str(streaming_error)
                            }

                        moderation_message = (
                            "Îmi pare rău, dar nu pot răspunde la această întrebare deoarece conținutul este considerat "
                            "nepotrivit. Te rog să îmi pui o întrebare diferită despre educație sau alte subiecte constructive.")

                        moderation_message_id = None
                        try:
                            moderation_message_id = (
                                ChatDatabaseOperations.add_single_message(
                                    session_id,
                                    "assistant",
                                    moderation_message,
                                    [content_filter_info],
                                )
                            )
                        except Exception as db_ex:
                            logger.error(f"Chat: Failed to save moderation response to database: {str(db_ex)}")

                        words = moderation_message.split()
                        for i, word in enumerate(words):
                            if i == 0:
                                yield f"data: {json.dumps({'text': word})}\n\n"
                            else:
                                yield f"data: {json.dumps({'text': ' ' + word})}\n\n"

                        completion_data = {
                            'text': '',
                            'done': True,
                            'moderation': True,
                            'content_filter': content_filter_info
                        }
                        if moderation_message_id:
                            completion_data["message_id"] = moderation_message_id
                        yield f"data: {json.dumps(completion_data)}\n\n"
                        logger.info(
                            f"Chat: Streaming completed with moderation block for session {session_id}"
                        )
                        return

                completion_data = {'text': '', 'done': True}
                if sources:
                    completion_data['sources'] = sources
                if assistant_message_id:
                    completion_data["message_id"] = assistant_message_id
                yield f"data: {json.dumps(completion_data)}\n\n"
                logger.info(
                    f"Chat: Streaming completed successfully for session {session_id}"
                )

            except Exception as ex:
                logger.error(f"Chat: Unexpected error in streaming: {str(ex)}")
                yield f"data: {json.dumps({'error': str(ex), 'done': True})}\n\n"

        return StreamingResponse(
            stream_generator(),
            media_type=TEXT_EVENT_STREAM,
            headers={
                'Cache-Control': 'no-cache',
                'Connection': 'keep-alive',
                'X-Session-ID': session_id,
                'X-Persona': persona,
                'X-Version': 'v2'
            }
        )

    async def _create_error_response(self, error_message: str, session_id: str, persona: str):
        """Create error response in streaming format"""

        async def error_generator():
            yield f"data: {json.dumps({'text': error_message, 'error': True, 'done': True})}\n\n"

        return StreamingResponse(
            error_generator(),
            media_type="text/event-stream",
            headers={
                'Cache-Control': 'no-cache',
                'Connection': 'keep-alive',
                'X-Session-ID': session_id,
                'X-Persona': persona,
                'X-Version': 'v2',
                'X-Error': 'true'
            },
            status_code=500
        )

    def _prepare_sources_for_db(self, sources: list) -> list | None:
        """Prepare sources for database storage"""
        if not sources:
            return None

        sources_for_db = []
        for src in sources:
            if isinstance(src, dict):
                sources_for_db.append({
                    "filename": src.get("filename", ""),
                    "content": src.get("content", ""),
                    "score": src.get("score", 0.0)
                })
            else:
                sources_for_db.append({
                    "filename": str(src),
                    "content": ""
                })
        return sources_for_db
