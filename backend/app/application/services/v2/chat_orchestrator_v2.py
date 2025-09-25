import asyncio
import logging
import uuid
import json
import os
from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.domain.entities.chat_entities import RequestBody
from app.application.services.v2.input_moderation_service import InputModerationService
from app.application.services.v2.language_detection_v2 import LanguageDetectionV2Service
from app.infrastructure.database.chat_history_service import ChatHistoryService
from app.application.services.llm.openai_service import OpenAIService
from app.application.services.personas_service import PersonasService
from app.application.services.rag_service_v2 import RAGServiceV2

logger = logging.getLogger(__name__)

class ChatOrchestratorV2:
    """
    Main orchestrator V2 chat 
    """
    
    def __init__(self, 
                 moderation_service: InputModerationService,
                 language_service: LanguageDetectionV2Service,
                 openai_service: OpenAIService,
                 personas_service: PersonasService,
                 rag_service: RAGServiceV2):
        self.moderation = moderation_service
        self.language = language_service
        self.openai = openai_service
        self.personas = personas_service
        self.rag = rag_service
    
    async def process_chat_message(self, 
                                  request_body: RequestBody,  # Same as V1
                                  session_id: str, 
                                  request,
                                  db: Session) -> StreamingResponse:
        """
        Main V2 processing pipeline
        """
        
        user_query = request_body.messages[-1].content
        final_session_id = session_id or str(uuid.uuid4())
        
        logger.info(f"V2: Processing query: '{user_query[:50]}...' (session: {final_session_id})")
        
        try:
            logger.info(f"V2: Starting async tasks for session {final_session_id}")
            
            # Step 1: Async Input Moderation
            moderation_task = asyncio.create_task(
                self.moderation.validate_input_async(user_query)
            )
            logger.debug("V2: Moderation task created")
            
            # Step 2: Language detection in parallel (fast)
            language_task = asyncio.create_task(
                self._detect_language_async(user_query)
            )
            logger.debug("V2: Language detection task created")
            
            # Step 3: Session handling in parallel
            session_task = asyncio.create_task(
                self._handle_session_async(final_session_id, request_body.persona, db)
            )
            logger.debug("V2: Session handling task created")
            
            logger.info("V2: Waiting for async tasks to complete...")
            # Wait for critical tasks
            moderation_result, detected_language, session_info = await asyncio.gather(
                moderation_task, language_task, session_task
            )
            logger.info("V2: All async tasks completed")
            
            # Check moderation result
            if not moderation_result.is_allowed:
                logger.warning(f"V2: Content blocked - {moderation_result.reason}")
                return await self._create_error_response(
                    f"Content not allowed: {moderation_result.reason}",
                    final_session_id, 
                    session_info.get('persona', 'elev')
                )
            
            logger.info(f"V2: Content approved, detected language: {detected_language}")
            
            # Step 4: Context retrieval
            context_messages = await self._get_context_messages(final_session_id, db, limit=6)
            
            # Step 5: RAG processing
            try:
                rag_result = await self._simple_rag_processing(
                    user_query, session_info.get('persona', 'elev'), context_messages
                )
                
                if rag_result['has_context']:
                    enhanced_prompt = rag_result['enhanced_prompt']
                    sources = rag_result['sources']
                else:
                    # No context found - use default system prompt
                    enhanced_prompt = self.personas.get_system_prompt(session_info.get('persona', 'elev'))
                    sources = []
                    
            except Exception as e:
                logger.error(f"V2: RAG processing failed: {str(e)}")
                enhanced_prompt = self.personas.get_system_prompt(session_info.get('persona', 'elev'))
                sources = []
            
            # Step 6: Create streaming response
            return await self._create_streaming_response(
                enhanced_prompt, sources, final_session_id, 
                session_info.get('persona', 'elev'), request_body, db, request
            )
            
        except HTTPException:
            raise  # Re-raise HTTP exceptions
        except Exception as e:
            logger.error(f"V2: Error processing chat: {str(e)}")
            return await self._create_error_response(
                "Internal server error", final_session_id, "elev"
            )
    
    async def _detect_language_async(self, text: str) -> str:
        """Async wrapper for language detection (runs sync method in thread pool)"""
        logger.debug(f"V2: Starting language detection for: '{text[:30]}...'")
        try:
            import asyncio
            import concurrent.futures
            
            # Run the synchronous language detection in a thread pool
            with concurrent.futures.ThreadPoolExecutor() as executor:
                result = await asyncio.get_event_loop().run_in_executor(
                    executor, self.language.detect_primary_language, text
                )
            
            logger.info(f"V2: Language detection completed: {result}")
            return result
        except Exception as e:
            logger.error(f"V2: Language detection failed: {str(e)}")
            return "unknown"
    
    async def _handle_session_async(self, session_id: str, persona: str, db: Session):
        """Async session handling"""
        chat_history = ChatHistoryService(db)
        
        # Check if session exists
        session = chat_history.get_session(session_id)
        if session:
            # Use existing session's persona
            return {
                'session_id': session_id,
                'persona': session.persona,
                'exists': True
            }
        else:
            # New session - need persona from request body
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
        """Get recent context messages (optimized for V2)"""
        chat_history = ChatHistoryService(db)
        messages = chat_history.get_session_messages(session_id)
        
        # Get last N messages for context
        recent_messages = messages[-limit:] if len(messages) > limit else messages
        
        # Format for context
        context_messages = []
        for msg in recent_messages:
            context_messages.append({"role": msg.role, "content": msg.content})
        
        logger.debug(f"V2: Retrieved {len(context_messages)} context messages")
        return context_messages
    
    async def _simple_rag_processing(self, query: str, persona: str, context_messages: list):
        """Simplified RAG processing for V2 - no cross-lingual complexity"""
        try:
            # Use existing RAG service but in a simplified way
            context_data = await self.rag.enhance_prompt_with_context(
                query, persona, recent_chat=context_messages
            )
            
            if context_data['has_context']:
                enhanced_prompt = self.rag.format_enhanced_prompt(
                    self.personas.get_system_prompt(persona), 
                    context_data
                )
                
                return {
                    'has_context': True,
                    'enhanced_prompt': enhanced_prompt,
                    'sources': context_data.get('sources', [])
                }
            else:
                return {
                    'has_context': False,
                    'enhanced_prompt': None,
                    'sources': []
                }
                
        except Exception as e:
            logger.error(f"V2: RAG processing error: {str(e)}")
            return {
                'has_context': False,
                'enhanced_prompt': None,
                'sources': []
            }
    
    async def _create_streaming_response(self, enhanced_prompt: str, sources: list, 
                                       session_id: str, persona: str, request_body: RequestBody, 
                                       db: Session, request):
        async def v2_stream_generator():
            full_response = ""
            
            logger.debug(f"V2: Starting streaming response for session {session_id}")
            
            # Send sources early if available
            if sources:
                yield f"data: {json.dumps({'sources': sources})}\\n\\n"
                logger.debug(f"V2: Sent {len(sources)} sources early in stream")
            
            try:
                # Save user message first
                chat_history = ChatHistoryService(db)
                chat_history.add_message(session_id, "user", request_body.messages[-1].content)
                
                # Get model parameters
                model_params = self.personas.get_model_parameters(persona)
                logger.info(f"V2: Model params for {persona}: max_tokens={model_params['max_tokens']}, temperature={model_params['temperature']}")
                
                # Log the complete prompt being sent to LLM
                messages_to_send = [
                    {"role": "system", "content": enhanced_prompt},
                    *[{"role": msg.role, "content": msg.content} for msg in request_body.messages]
                ]
                
                # Stream directly from OpenAI - no buffering or chunk optimization
                async for text_chunk in self.openai.instance_stream_chat_completion(
                    messages=messages_to_send,
                    max_tokens=model_params["max_tokens"],
                    temperature=model_params["temperature"]
                ):
                    if await request.is_disconnected():
                        logger.info(f"V2: Client disconnected for session {session_id}")
                        break
                    
                    if text_chunk:
                        full_response += text_chunk
                        yield f"data: {json.dumps({'text': text_chunk})}\\n\\n"
                
                # Save complete response to database
                if full_response and not await request.is_disconnected():
                    # Count tokens in response
                    response_token_count = self._estimate_token_count(full_response)
                    max_allowed = model_params['max_tokens']
                    
                    logger.info(f"V2: Response completed for {persona} - Length: {len(full_response)} chars, Estimated tokens: {response_token_count}/{max_allowed} ({response_token_count/max_allowed*100:.1f}%)")
                    
                    sources_for_db = self._prepare_sources_for_db(sources)
                    chat_history.add_message(session_id, "assistant", full_response, sources_for_db)
                    logger.debug("V2: Assistant response saved to database")
                
                # Send completion signal
                completion_data = {'text': '', 'done': True}
                if sources:
                    completion_data['sources'] = sources
                yield f"data: {json.dumps(completion_data)}\\n\\n"
                
            except Exception as ex:
                logger.error(f"V2: Error in streaming for session {session_id}: {str(ex)}")
                yield f"data: {json.dumps({'error': str(ex), 'done': True})}\\n\\n"
        
        return StreamingResponse(
            v2_stream_generator(),
            media_type="text/event-stream",
            headers={
                'Cache-Control': 'no-cache',
                'Connection': 'keep-alive',
                'X-Session-ID': session_id,
                'X-Persona': persona,
                'X-Version': 'v2'  # Mark as V2
            }
        )
    
    async def _create_error_response(self, error_message: str, session_id: str, persona: str):
        """Create error response in streaming format"""
        async def error_generator():
            yield f"data: {json.dumps({'text': error_message, 'error': True, 'done': True})}\\n\\n"
        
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
            status_code=400
        )
    
    def _estimate_token_count(self, text: str) -> int:
        """Estimate token count for text (rough approximation)"""
        if not text:
            return 0
        
        # Rough estimation: ~4 characters per token for Romanian/English
        # More accurate would be using tiktoken, but this gives a good approximation
        char_count = len(text)
        estimated_tokens = max(1, char_count // 4)
        
        return estimated_tokens
    
    def _prepare_sources_for_db(self, sources: list) -> list:
        """Prepare sources for database storage (same as V1)"""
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
