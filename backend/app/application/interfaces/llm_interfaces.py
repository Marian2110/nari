"""
LLM Service Interfaces - Following SOLID principles and Clean Architecture
"""

from abc import ABC, abstractmethod
from typing import AsyncGenerator, List, Dict, Any, Optional
from dataclasses import dataclass


@dataclass
class ChatMessage:
    """Standard chat message format"""
    role: str  # 'system', 'user', 'assistant'
    content: str


@dataclass 
class ChatCompletionRequest:
    """Chat completion request parameters"""
    messages: List[ChatMessage]
    max_tokens: int = 4096
    temperature: float = 1.0
    stream: bool = True
    model: Optional[str] = None


@dataclass
class ChatCompletionChunk:
    """Chat completion streaming chunk"""
    content: str
    finish_reason: Optional[str] = None
    model: Optional[str] = None


class ILLMService(ABC):
    """Interface for Large Language Model services"""
    
    @abstractmethod
    async def stream_chat_completion(self, request: ChatCompletionRequest) -> AsyncGenerator[ChatCompletionChunk, None]:
        """
        Stream a chat completion response.
        
        Args:
            request: Chat completion request with messages and parameters
            
        Yields:
            ChatCompletionChunk: Streaming chunks of the completion
        """
        pass
    
    @abstractmethod
    async def complete_chat(self, request: ChatCompletionRequest) -> str:
        """
        Complete a chat request and return the full response.
        
        Args:
            request: Chat completion request with messages and parameters
            
        Returns:
            Complete response text
        """
        pass
    
    @abstractmethod
    def get_model_info(self) -> Dict[str, Any]:
        """
        Get information about the LLM model.
        
        Returns:
            Dictionary with model information
        """
        pass


class ILLMServiceFactory(ABC):
    """Factory interface for creating LLM services"""
    
    @abstractmethod
    def create_llm_service(self, model_name: Optional[str] = None) -> ILLMService:
        """
        Create an LLM service instance.
        
        Args:
            model_name: Optional specific model to use
            
        Returns:
            LLM service instance
        """
        pass
