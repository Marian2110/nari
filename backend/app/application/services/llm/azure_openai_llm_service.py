"""
Azure OpenAI LLM Service - Single responsibility for chat completions with dependency injection
"""

import logging
from typing import AsyncGenerator, List, Dict, Any, Optional

from openai.lib.azure import AzureOpenAI

from app.application.interfaces.llm_interfaces import (
    ILLMService, ChatCompletionRequest, ChatCompletionChunk, ChatMessage
)
from app.core.config import settings

logger = logging.getLogger(__name__)


class AzureOpenAILLMService(ILLMService):
    """
    Azure OpenAI LLM service implementation.
    
    Single Responsibility: Handle Azure OpenAI chat completions only.
    No static methods, fully injectable and testable.
    """
    
    def __init__(self, 
                 api_key: str = None,
                 api_version: str = None,
                 azure_endpoint: str = None,
                 deployment_name: str = None):
        """
        Initialize Azure OpenAI LLM service.
        
        Args:
            api_key: Azure OpenAI API key
            api_version: Azure OpenAI API version
            azure_endpoint: Azure OpenAI endpoint
            deployment_name: Model deployment name
        """
        self.api_key = api_key or settings.AZURE_OPENAI_API_KEY
        self.api_version = api_version or settings.AZURE_OPENAI_API_VERSION
        self.azure_endpoint = azure_endpoint or settings.AZURE_OPENAI_ENDPOINT
        self.deployment_name = deployment_name or settings.AZURE_OPENAI_DEPLOYMENT_NAME
        
        # Configure with optimized timeouts and connection pooling
        import httpx
        
        self.client = AzureOpenAI(
            api_key=self.api_key,
            api_version=self.api_version,
            azure_endpoint=self.azure_endpoint,
            timeout=httpx.Timeout(30.0, connect=5.0),  # 30s total, 5s connect
            max_retries=2,
            http_client=httpx.Client(
                limits=httpx.Limits(
                    max_connections=20,
                    max_keepalive_connections=5
                ),
                timeout=httpx.Timeout(30.0, connect=5.0)
            )
        )
        
        logger.info(f"✅ AzureOpenAILLMService initialized (deployment: {self.deployment_name})")
    
    async def stream_chat_completion(self, request: ChatCompletionRequest) -> AsyncGenerator[ChatCompletionChunk, None]:
        """
        Stream a chat completion using Azure OpenAI.
        
        Args:
            request: Chat completion request with messages and parameters
            
        Yields:
            ChatCompletionChunk: Streaming chunks of the completion
        """
        try:
            logger.debug(f"🔄 Starting streaming chat completion with {len(request.messages)} messages")
            
            # Convert our ChatMessage format to OpenAI format
            openai_messages = [
                {"role": msg.role, "content": msg.content}
                for msg in request.messages
            ]
            
            # Use deployment from request or default
            model = request.model or self.deployment_name
            
            response = self.client.chat.completions.create(
                model=model,
                messages=openai_messages,
                max_tokens=request.max_tokens,
                temperature=request.temperature,
                stream=request.stream
            )
            
            chunk_count = 0
            for chunk in response:
                if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content is not None:
                    content = chunk.choices[0].delta.content
                    finish_reason = chunk.choices[0].finish_reason if chunk.choices else None
                    
                    yield ChatCompletionChunk(
                        content=content,
                        finish_reason=finish_reason,
                        model=model
                    )
                    
                    chunk_count += 1
            
            logger.debug(f"✅ Streaming completed: {chunk_count} chunks generated")
            
        except Exception as e:
            logger.error(f"❌ Error in streaming chat completion: {e}")
            # Yield error chunk
            yield ChatCompletionChunk(
                content=f"Error: {str(e)}",
                finish_reason="error",
                model=request.model or self.deployment_name
            )
            raise
    
    async def complete_chat(self, request: ChatCompletionRequest) -> str:
        """
        Complete a chat request and return the full response.
        
        Args:
            request: Chat completion request with messages and parameters
            
        Returns:
            Complete response text
        """
        try:
            logger.debug(f"🔄 Starting non-streaming chat completion with {len(request.messages)} messages")
            
            # Convert our ChatMessage format to OpenAI format
            openai_messages = [
                {"role": msg.role, "content": msg.content}
                for msg in request.messages
            ]
            
            # Use deployment from request or default
            model = request.model or self.deployment_name
            
            response = self.client.chat.completions.create(
                model=model,
                messages=openai_messages,
                max_tokens=request.max_tokens,
                temperature=request.temperature,
                stream=False  # Non-streaming
            )
            
            if response.choices and response.choices[0].message:
                content = response.choices[0].message.content
                logger.debug(f"✅ Non-streaming completion successful: {len(content)} characters")
                return content
            else:
                raise ValueError("No response content received from Azure OpenAI")
            
        except Exception as e:
            logger.error(f"❌ Error in non-streaming chat completion: {e}")
            raise
    
    def get_model_info(self) -> Dict[str, Any]:
        """
        Get information about the Azure OpenAI model.
        
        Returns:
            Dictionary with model information
        """
        return {
            "provider": "Azure OpenAI",
            "deployment_name": self.deployment_name,
            "api_version": self.api_version,
            "endpoint": self.azure_endpoint,
            "service_type": "chat_completion",
            "streaming_supported": True,
            "max_tokens_supported": 4096,
            "temperature_range": [0.0, 2.0]
        }
    
    def create_chat_message(self, role: str, content: str) -> ChatMessage:
        """
        Helper method to create ChatMessage instances.
        
        Args:
            role: Message role ('system', 'user', 'assistant')
            content: Message content
            
        Returns:
            ChatMessage instance
        """
        return ChatMessage(role=role, content=content)
    
    def create_request(self,
                      messages: List[ChatMessage],
                      max_tokens: int = 4096,
                      temperature: float = 1.0,
                      stream: bool = True,
                      model: Optional[str] = None) -> ChatCompletionRequest:
        """
        Helper method to create ChatCompletionRequest instances.
        
        Args:
            messages: List of chat messages
            max_tokens: Maximum tokens to generate
            temperature: Generation temperature
            stream: Whether to stream response
            model: Optional specific model/deployment
            
        Returns:
            ChatCompletionRequest instance
        """
        return ChatCompletionRequest(
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            stream=stream,
            model=model
        )
    
    def is_available(self) -> bool:
        """
        Check if the service is properly configured and available.
        
        Returns:
            True if service is available
        """
        required_settings = [
            self.api_key,
            self.api_version,
            self.azure_endpoint,
            self.deployment_name
        ]
        
        return all(required_settings)
