"""
Core interfaces for translation and cross-lingual functionality.
Follows SOLID principles - Dependency Inversion Principle.
"""
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum


class Language(Enum):
    """Supported languages enumeration"""
    ROMANIAN = "ro"
    ENGLISH = "en"
    MIXED = "mixed"
    UNKNOWN = "unknown"


@dataclass
class TranslationResult:
    """Value object for translation results"""
    original_text: str
    translated_text: str
    source_language: Language
    target_language: Language
    confidence: float
    source: str  # "cache", "api", "fallback"


@dataclass
class QueryVariant:
    """Value object for query variants in cross-lingual search"""
    query: str
    language: Language
    variant_type: str  # "original", "translated", "simplified"
    weight: float
    priority: int


class ILanguageDetector(ABC):
    """Interface for language detection"""
    
    @abstractmethod
    def detect_language(self, text: str) -> Language:
        """Detect the primary language of a text"""
        pass


class ITranslator(ABC):
    """Interface for text translation"""
    
    @abstractmethod
    async def translate(
        self, 
        text: str, 
        target_language: Language, 
        context: Optional[str] = None
    ) -> TranslationResult:
        """Translate text to target language"""
        pass


class ICacheManager(ABC):
    """Interface for caching translation results"""
    
    @abstractmethod
    def get(self, key: str) -> Optional[str]:
        """Get cached translation"""
        pass
    
    @abstractmethod
    def set(self, key: str, value: str) -> None:
        """Store translation in cache"""
        pass
    
    @abstractmethod
    def clear(self) -> None:
        """Clear all cached translations"""
        pass

    @abstractmethod
    def create_cache_key(self, text, target_language, context):
        """Create cache key for translation request"""
        pass


class IQueryProcessor(ABC):
    """Interface for query processing and enhancement"""
    
    @abstractmethod
    def preprocess_query(self, query: str, persona: str = "elev") -> str:
        """Preprocess and enhance query for better search results"""
        pass
    
    @abstractmethod
    def simplify_query(self, query: str, language: Language) -> str:
        """Simplify complex queries"""
        pass


class IQueryExpander(ABC):
    """Interface for query expansion with synonyms and context"""
    
    @abstractmethod
    def expand_with_synonyms(self, query: str, max_expansions: int = 2) -> str:
        """Expand query with synonyms and related terms"""
        pass


class ICrossLingualSearchEngine(ABC):
    """Interface for cross-lingual search orchestration"""
    
    @abstractmethod
    async def create_query_variants(
        self, 
        original_query: str, 
        persona: str = "elev"
    ) -> List[QueryVariant]:
        """Create multiple variants of a query for cross-lingual search"""
        pass
    
    @abstractmethod
    def calculate_adjusted_score(
        self, 
        original_score: float, 
        query_variant: QueryVariant,
        match_language: Optional[Language] = None
    ) -> float:
        """Calculate adjusted score for cross-lingual matches"""
        pass
