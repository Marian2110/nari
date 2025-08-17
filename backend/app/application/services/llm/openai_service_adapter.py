"""
OpenAI Service Adapter - Maintains compatibility with legacy static method usage
"""

import logging
from typing import AsyncGenerator, List, Dict, Any

from app.application.interfaces.llm_interfaces import ILLMService, ChatMessage, ChatCompletionRequest
from app.application.services.llm.azure_openai_llm_service import AzureOpenAILLMService

logger = logging.getLogger(__name__)


class OpenAIServiceAdapter:
    """
    Adapter to maintain compatibility with legacy OpenAIService static methods.
    
    This adapter allows existing code to continue working while gradually migrating
    to the new SOLID architecture with dependency injection.
    """
    
    def __init__(self, llm_service: ILLMService = None):
        """
        Initialize adapter with an LLM service.
        
        Args:
            llm_service: LLM service implementation (defaults to AzureOpenAILLMService)
        """
        self._llm_service = llm_service or AzureOpenAILLMService()
        logger.info("✅ OpenAIServiceAdapter initialized with dependency injection")
    
    @staticmethod
    async def stream_chat_completion(messages, max_tokens=4096, temperature=1.0):
        """
        Legacy static method for streaming chat completion.
        
        Maintains backward compatibility while using new SOLID architecture internally.
        
        Args:
            messages: List of message objects in OpenAI format
            max_tokens: Maximum number of tokens to generate
            temperature: Controls randomness (0-1)
            
        Returns:
            An async generator yielding completion chunks as they arrive
        """
        try:
            logger.debug(f"🔄 Legacy stream_chat_completion called with {len(messages)} messages")
            
            # Create default service for static usage
            llm_service = AzureOpenAILLMService()
            
            # Convert legacy format to new format
            chat_messages = []
            for msg in messages:
                if isinstance(msg, dict):
                    chat_messages.append(ChatMessage(
                        role=msg.get('role', 'user'),
                        content=msg.get('content', '')
                    ))
                else:
                    # Handle other formats if needed
                    logger.warning(f"Unexpected message format: {type(msg)}")
                    continue
            
            # Create request
            request = ChatCompletionRequest(
                messages=chat_messages,
                max_tokens=max_tokens,
                temperature=temperature,
                stream=True
            )
            
            # Stream using new service
            async for chunk in llm_service.stream_chat_completion(request):
                yield chunk.content
                
        except Exception as e:
            logger.error(f"❌ Error in legacy streaming chat completion: {e}")
            yield f"Error: {str(e)}"
            raise
    
    async def instance_stream_chat_completion(self, messages, max_tokens=4096, temperature=1.0):
        """
        Instance method for streaming chat completion using injected service.
        
        Args:
            messages: List of message objects in OpenAI format  
            max_tokens: Maximum number of tokens to generate
            temperature: Controls randomness (0-1)
            
        Returns:
            An async generator yielding completion chunks as they arrive
        """
        try:
            logger.debug(f"🔄 Instance stream_chat_completion called with {len(messages)} messages")
            
            # Convert legacy format to new format
            chat_messages = []
            for msg in messages:
                if isinstance(msg, dict):
                    chat_messages.append(ChatMessage(
                        role=msg.get('role', 'user'),
                        content=msg.get('content', '')
                    ))
                else:
                    logger.warning(f"Unexpected message format: {type(msg)}")
                    continue
            
            # Create request
            request = ChatCompletionRequest(
                messages=chat_messages,
                max_tokens=max_tokens,
                temperature=temperature,
                stream=True
            )
            
            # Stream using injected service
            async for chunk in self._llm_service.stream_chat_completion(request):
                yield chunk.content
                
        except Exception as e:
            logger.error(f"❌ Error in instance streaming chat completion: {e}")
            yield f"Error: {str(e)}"
            raise
    
    async def complete_chat_full(self, messages, max_tokens=4096, temperature=1.0) -> str:
        """
        Complete a chat request and return the full response.
        
        Args:
            messages: List of message objects in OpenAI format
            max_tokens: Maximum number of tokens to generate
            temperature: Controls randomness (0-1)
            
        Returns:
            Complete response text
        """
        try:
            logger.debug(f"🔄 Complete chat called with {len(messages)} messages")
            
            # Convert legacy format to new format
            chat_messages = []
            for msg in messages:
                if isinstance(msg, dict):
                    chat_messages.append(ChatMessage(
                        role=msg.get('role', 'user'),
                        content=msg.get('content', '')
                    ))
                else:
                    logger.warning(f"Unexpected message format: {type(msg)}")
                    continue
            
            # Create request
            request = ChatCompletionRequest(
                messages=chat_messages,
                max_tokens=max_tokens,
                temperature=temperature,
                stream=False
            )
            
            # Get complete response using injected service
            return await self._llm_service.complete_chat(request)
            
        except Exception as e:
            logger.error(f"❌ Error in complete chat: {e}")
            raise
    
    def get_service_info(self) -> Dict[str, Any]:
        """
        Get information about the underlying LLM service.
        
        Returns:
            Dictionary with service information
        """
        return {
            "adapter_class": self.__class__.__name__,
            "underlying_service": self._llm_service.__class__.__name__,
            "service_info": self._llm_service.get_model_info(),
            "compatibility_mode": True
        }
