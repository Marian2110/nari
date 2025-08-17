"""
Search strategy implementations following Strategy pattern.
Separates different search approaches for better maintainability.
"""
import logging
import re
from typing import List, Dict, Any
from abc import ABC

from app.domain.interfaces.query_processing_interfaces import (
    ISearchStrategy, SearchResult, SearchMethod
)
from app.application.services.document_query_service import DocumentQueryService

logger = logging.getLogger(__name__)


class VectorSearchStrategy(ISearchStrategy):
    """
    Pure vector similarity search strategy.
    Uses semantic embeddings for document retrieval.
    """

    def __init__(self, document_service: DocumentQueryService):
        """Initialize with document query service."""
        self.document_service = document_service
        logger.info("✅ VectorSearchStrategy initialized")

    async def search(self, query: str, limit: int = 10) -> List[SearchResult]:
        """Execute vector similarity search."""
        logger.debug(f"🔍 Vector search: '{query[:50]}...' (limit: {limit})")

        try:
            # Execute vector search using document service
            raw_results = self.document_service.search_documents(query, k=limit)
            
            # Convert to standardized SearchResult format
            search_results = []
            for doc in raw_results:
                result = SearchResult(
                    content=doc.get('content', ''),
                    source=doc.get('source', 'unknown'),
                    score=doc.get('score', 0.0),
                    metadata={
                        'content_type': doc.get('content_type', 'text'),
                        'page': doc.get('page', None),
                        'section': doc.get('section', None),
                        **doc  # Include all original metadata
                    },
                    search_method=SearchMethod.VECTOR_ONLY
                )
                search_results.append(result)

            logger.info(f"🔍 Vector search returned {len(search_results)} results")
            return search_results

        except Exception as e:
            logger.error(f"❌ Vector search failed: {e}")
            return []

    def get_method(self) -> SearchMethod:
        """Get the search method this strategy implements."""
        return SearchMethod.VECTOR_ONLY


class KeywordSearchStrategy(ISearchStrategy):
    """
    Keyword-based search strategy.
    Uses term frequency and keyword matching.
    """

    def __init__(self, document_service: DocumentQueryService):
        """Initialize with document query service."""
        self.document_service = document_service
        self._stopwords = self._load_stopwords()
        logger.info("✅ KeywordSearchStrategy initialized")

    def _load_stopwords(self) -> set:
        """Load Romanian stopwords for filtering."""
        return {
            'și', 'sau', 'dar', 'că', 'de', 'la', 'în', 'cu', 'pe', 'pentru',
            'din', 'prin', 'către', 'despre', 'după', 'înainte', 'între',
            'acest', 'această', 'acestea', 'aceste', 'un', 'una', 'unei',
            'ce', 'cum', 'când', 'unde', 'cine', 'care', 'al', 'a', 'ai', 'ale'
        }

    async def search(self, query: str, limit: int = 10) -> List[SearchResult]:
        """Execute keyword-based search."""
        logger.debug(f"🔍 Keyword search: '{query[:50]}...' (limit: {limit})")

        try:
            # Extract keywords from query
            keywords = self._extract_keywords(query)
            if not keywords:
                logger.warning("No keywords extracted from query")
                return []

            # Get all documents first (using vector search as base)
            all_docs = self.document_service.search_documents("", k=100)  # Get more docs for keyword filtering

            # Score documents based on keyword matches
            scored_results = []
            for doc in all_docs:
                keyword_score = self._calculate_keyword_score(doc.get('content', ''), keywords)
                if keyword_score > 0:
                    result = SearchResult(
                        content=doc.get('content', ''),
                        source=doc.get('source', 'unknown'),
                        score=keyword_score,
                        metadata={
                            'keyword_matches': self._find_keyword_matches(doc.get('content', ''), keywords),
                            'content_type': doc.get('content_type', 'text'),
                            **doc
                        },
                        search_method=SearchMethod.KEYWORD_ONLY
                    )
                    scored_results.append(result)

            # Sort by keyword score and limit results
            scored_results.sort(key=lambda x: x.score, reverse=True)
            final_results = scored_results[:limit]

            logger.info(f"🔍 Keyword search returned {len(final_results)} results")
            return final_results

        except Exception as e:
            logger.error(f"❌ Keyword search failed: {e}")
            return []

    def _extract_keywords(self, query: str, min_length: int = 3) -> List[str]:
        """Extract meaningful keywords from query."""
        # Remove punctuation and split
        words = re.findall(r'\b\w+\b', query.lower())
        
        # Filter stopwords and short words
        keywords = [
            word for word in words 
            if len(word) >= min_length and word not in self._stopwords
        ]
        
        logger.debug(f"Extracted {len(keywords)} keywords: {keywords}")
        return keywords

    def _calculate_keyword_score(self, content: str, keywords: List[str]) -> float:
        """Calculate keyword-based score for content."""
        if not content or not keywords:
            return 0.0

        content_lower = content.lower()
        content_words = content_lower.split()
        total_words = len(content_words)

        if total_words == 0:
            return 0.0

        score = 0.0
        for keyword in keywords:
            # Term frequency
            tf = content_lower.count(keyword) / total_words
            score += tf * 0.5  # Weight for term frequency

        return min(score, 1.0)  # Cap at 1.0

    def _find_keyword_matches(self, content: str, keywords: List[str]) -> List[str]:
        """Find which keywords matched in the content."""
        content_lower = content.lower()
        matches = [kw for kw in keywords if kw in content_lower]
        return matches

    def get_method(self) -> SearchMethod:
        """Get the search method this strategy implements."""
        return SearchMethod.KEYWORD_ONLY


class HybridSearchStrategy(ISearchStrategy):
    """
    Hybrid search strategy combining vector and keyword approaches.
    Uses both semantic similarity and keyword matching.
    """

    def __init__(
        self, 
        document_service: DocumentQueryService,
        vector_weight: float = 0.7,
        keyword_weight: float = 0.3
    ):
        """Initialize with document service and search weights."""
        self.document_service = document_service
        self.vector_weight = vector_weight
        self.keyword_weight = keyword_weight
        
        # Initialize component strategies
        self.vector_strategy = VectorSearchStrategy(document_service)
        self.keyword_strategy = KeywordSearchStrategy(document_service)
        
        logger.info(f"✅ HybridSearchStrategy initialized (vector: {vector_weight}, keyword: {keyword_weight})")

    async def search(self, query: str, limit: int = 10) -> List[SearchResult]:
        """Execute hybrid search combining vector and keyword results."""
        logger.debug(f"🔍 Hybrid search: '{query[:50]}...' (limit: {limit})")

        try:
            # Execute both search strategies
            vector_results = await self.vector_strategy.search(query, limit * 2)  # Get more for merging
            keyword_results = await self.keyword_strategy.search(query, limit * 2)

            # Merge and re-score results
            merged_results = self._merge_results(vector_results, keyword_results)
            
            # Sort by hybrid score and limit
            merged_results.sort(key=lambda x: x.score, reverse=True)
            final_results = merged_results[:limit]

            logger.info(f"🔍 Hybrid search returned {len(final_results)} results")
            return final_results

        except Exception as e:
            logger.error(f"❌ Hybrid search failed: {e}")
            return []

    def _merge_results(self, vector_results: List[SearchResult], keyword_results: List[SearchResult]) -> List[SearchResult]:
        """Merge vector and keyword results with hybrid scoring."""
        # Create a mapping of source+content to results for deduplication
        result_map = {}

        # Process vector results
        for result in vector_results:
            key = f"{result.source}_{hash(result.content)}"
            result_map[key] = {
                'result': result,
                'vector_score': result.score,
                'keyword_score': 0.0
            }

        # Process keyword results and merge scores
        for result in keyword_results:
            key = f"{result.source}_{hash(result.content)}"
            if key in result_map:
                # Document found in both - update keyword score
                result_map[key]['keyword_score'] = result.score
            else:
                # Keyword-only result
                result_map[key] = {
                    'result': result,
                    'vector_score': 0.3,  # Lower base score for keyword-only
                    'keyword_score': result.score
                }

        # Calculate hybrid scores and create final results
        hybrid_results = []
        for data in result_map.values():
            hybrid_score = (
                self.vector_weight * data['vector_score'] +
                self.keyword_weight * data['keyword_score']
            )
            
            # Update result with hybrid score and additional metadata
            result = data['result']
            result.score = hybrid_score
            result.search_method = SearchMethod.HYBRID
            result.metadata.update({
                'vector_score': data['vector_score'],
                'keyword_score': data['keyword_score'],
                'hybrid_weights': {
                    'vector': self.vector_weight,
                    'keyword': self.keyword_weight
                }
            })
            
            hybrid_results.append(result)

        return hybrid_results

    def get_method(self) -> SearchMethod:
        """Get the search method this strategy implements."""
        return SearchMethod.HYBRID


class SearchStrategyFactory:
    """
    Factory for creating search strategies.
    Allows dynamic strategy selection based on requirements.
    """

    @staticmethod
    def create_strategy(
        strategy_type: SearchMethod,
        document_service: DocumentQueryService,
        **kwargs
    ) -> ISearchStrategy:
        """Create a search strategy based on type."""
        
        if strategy_type == SearchMethod.VECTOR_ONLY:
            return VectorSearchStrategy(document_service)
        
        elif strategy_type == SearchMethod.KEYWORD_ONLY:
            return KeywordSearchStrategy(document_service)
        
        elif strategy_type == SearchMethod.HYBRID:
            vector_weight = kwargs.get('vector_weight', 0.7)
            keyword_weight = kwargs.get('keyword_weight', 0.3)
            return HybridSearchStrategy(
                document_service, 
                vector_weight=vector_weight,
                keyword_weight=keyword_weight
            )
        
        else:
            raise ValueError(f"Unknown search strategy type: {strategy_type}")

    @staticmethod
    def create_default_strategy(document_service: DocumentQueryService) -> ISearchStrategy:
        """Create default search strategy (Vector)."""
        return SearchStrategyFactory.create_strategy(SearchMethod.VECTOR_ONLY, document_service)
