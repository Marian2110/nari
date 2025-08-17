"""
Interfaces for query processing domain.
Separates concerns for query enhancement and processing.
"""
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum


class SearchMethod(Enum):
    """Available search methods"""
    VECTOR_ONLY = "vector"
    HYBRID = "hybrid"
    KEYWORD_ONLY = "keyword"


@dataclass
class QueryContext:
    """Context information for query processing"""
    persona: str
    recent_chat: Optional[List[str]] = None
    last_citations: Optional[List[str]] = None
    user_preferences: Optional[Dict[str, Any]] = None


@dataclass
class ProcessedQuery:
    """Result of query processing"""
    original_query: str
    processed_query: str
    enhancements_applied: List[str]
    confidence: float
    context_used: QueryContext


@dataclass
class SearchResult:
    """Standardized search result"""
    content: str
    source: str
    score: float
    metadata: Dict[str, Any]
    search_method: SearchMethod


class IQueryPreprocessor(ABC):
    """Interface for query preprocessing and enhancement"""
    
    @abstractmethod
    def preprocess(self, query: str, context: QueryContext) -> ProcessedQuery:
        """Preprocess and enhance a query"""
        pass


class IQueryExpander(ABC):
    """Interface for query expansion with synonyms and context"""
    
    @abstractmethod
    def expand(self, query: str, max_expansions: int = 2) -> str:
        """Expand query with relevant terms"""
        pass


class ISynonymProvider(ABC):
    """Interface for providing synonyms and related terms"""
    
    @abstractmethod
    def get_synonyms(self, term: str) -> List[str]:
        """Get synonyms for a term"""
        pass
    
    @abstractmethod
    def get_contextual_terms(self, term: str) -> List[str]:
        """Get contextually related terms"""
        pass


class IEducationalContextProvider(ABC):
    """Interface for educational context and patterns"""
    
    @abstractmethod
    def get_educational_patterns(self) -> Dict[str, str]:
        """Get educational query patterns and their enhancements"""
        pass
    
    @abstractmethod
    def get_persona_context(self, persona: str) -> str:
        """Get context enhancement for a specific persona"""
        pass


class ISearchStrategy(ABC):
    """Interface for different search strategies"""
    
    @abstractmethod
    async def search(self, query: str, limit: int = 10) -> List[SearchResult]:
        """Execute search with this strategy"""
        pass
    
    @abstractmethod
    def get_method(self) -> SearchMethod:
        """Get the search method this strategy implements"""
        pass


class IResultFilter(ABC):
    """Interface for filtering and ranking search results"""
    
    @abstractmethod
    def filter_results(self, results: List[SearchResult], query: str) -> List[SearchResult]:
        """Filter and rank results based on quality criteria"""
        pass


class IContextBuilder(ABC):
    """Interface for building context from search results"""
    
    @abstractmethod
    def build_context(self, results: List[SearchResult], max_tokens: int = 3000) -> str:
        """Build context string from search results"""
        pass
