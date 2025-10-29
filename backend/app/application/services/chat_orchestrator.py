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
from app.infrastructure.database.chat_history_service import ChatHistoryService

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

            # Run session load synchronously (needed for immediate processing)
            session_task = asyncio.create_task(
                self._handle_session_async(final_session_id, request_body.persona, db)
            )

            # Await only session load (needed for processing)
            session_info = await session_task

            logger.info(f"Chat: Starting pipeline, detected language: {detected_language}")

            # Step 2: Translation disabled by default (PRIMARY_LANGUAGE often 'ro')
            final_query = user_query

            # Step 3: Context retrieval (optional use)
            await self._get_context_messages(final_session_id, db, limit=6)

            # Step 4: RAG processing (using original query)
            try:
                rag_result = self._simple_rag_processing(
                    final_query, session_info.get('persona', 'elev')
                )

                if rag_result['has_context']:
                    enhanced_prompt = self.rag.format_enhanced_prompt(
                        self.personas.get_system_prompt(session_info.get('persona', 'elev')),
                        rag_result['context_data']
                    )
                    sources = rag_result['sources']
                else:
                    enhanced_prompt = self.personas.get_system_prompt(session_info.get('persona', 'elev'))
                    sources = []

            except Exception as e:
                logger.error(f"Chat: RAG processing failed: {str(e)}")
                enhanced_prompt = self.personas.get_system_prompt(session_info.get('persona', 'elev'))
                sources = []

            # Step 5: Create streaming response
            stream_sources = sources if include_sources else []

            return await self._create_streaming_response(
                enhanced_prompt, stream_sources, final_session_id,
                session_info.get('persona'), request_body, db, request,
                original_sources=sources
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

    async def _handle_session_async(self, session_id: str, persona: str, db: Session):
        """Async session handling"""
        chat_history = ChatHistoryService(db)

        session = chat_history.get_session(session_id)
        if session:
            return {
                'session_id': session_id,
                'persona': session.persona,
                'exists': True
            }
        else:
            if not persona:
                raise HTTPException(
                    status_code=400,
                    detail="Persona is required for new chat sessions. Please specify 'elev', 'profesor', or 'parinte'."
                )

            chat_history.create_session(session_id, persona)
            return {
                'session_id': session_id,
                'persona': persona,
                'exists': False
            }

    async def _get_context_messages(self, session_id: str, db: Session, limit: int = 6):
        """Get recent context messages"""
        chat_history = ChatHistoryService(db)
        messages = chat_history.get_session_messages(session_id)

        recent_messages = messages[-limit:] if len(messages) > limit else messages

        context_messages = []
        for msg in recent_messages:
            context_messages.append({"role": msg.role, "content": msg.content})

        return context_messages

    def _simple_rag_processing(self, query: str, persona: str):
        """Simplified RAG processing"""
        try:
            context_data = self.rag.enhance_prompt_with_context(query, persona)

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

    async def _create_streaming_response(self, enhanced_prompt: str, sources: list,
                                         session_id: str, persona: str, request_body: RequestBody,
                                         db: Session, request, original_sources: list | None = None):
        async def stream_generator():
            full_response = ""

            # Immediate status event
            yield f"data: {json.dumps({'status': 'processing'})}\n\n"

            # Stream sources immediately if available
            if sources:
                yield f"data: {json.dumps({'sources': sources})}\n\n"

            try:
                chat_history = ChatHistoryService(db)
                chat_history.add_message(session_id, "user", request_body.messages[-1].content)

                model_params = self.personas.get_model_parameters(persona)

                messages_for_llm = []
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
                if not streaming_failed and full_response and not await request.is_disconnected():
                    persist_sources = original_sources if original_sources is not None else sources
                    sources_for_db = self._prepare_sources_for_db(persist_sources)
                    chat_history.add_message(session_id, "assistant", full_response, sources_for_db)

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

                        try:
                            chat_history = ChatHistoryService(db)
                            chat_history.add_message(session_id, "assistant", moderation_message, [content_filter_info])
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
                        yield f"data: {json.dumps(completion_data)}\n\n"
                        return

                completion_data = {'text': '', 'done': True}
                if sources:
                    completion_data['sources'] = sources
                yield f"data: {json.dumps(completion_data)}\n\n"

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
