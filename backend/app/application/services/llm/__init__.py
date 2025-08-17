"""
LLM Services - SOLID Architecture

This module contains LLM services following SOLID principles:
- Single Responsibility: Each service handles only chat completions
- Open/Closed: Extensible via ILLMService interface
- Liskov Substitution: All implementations are interchangeable
- Interface Segregation: Clean LLM-specific interfaces
- Dependency Inversion: Depend on abstractions, not concretions
"""

from .azure_openai_llm_service import AzureOpenAILLMService
from .openai_service_adapter import OpenAIServiceAdapter

__all__ = [
    "AzureOpenAILLMService",
    "OpenAIServiceAdapter"
]
