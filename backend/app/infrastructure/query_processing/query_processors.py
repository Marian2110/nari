"""
Query preprocessing and expansion implementations.
Separates concerns for query enhancement.
"""
import logging
from typing import List

from app.domain.interfaces.query_processing_interfaces import (
    IQueryPreprocessor, IQueryExpander, ISynonymProvider, IEducationalContextProvider,
    QueryContext, ProcessedQuery
)
from app.infrastructure.query_processing.educational_context_provider import DefaultEducationalContextProvider
from app.infrastructure.query_processing.synonym_provider import EducationalSynonymProvider

logger = logging.getLogger(__name__)


class EducationalQueryPreprocessor(IQueryPreprocessor):
    """
    Educational domain query preprocessor.
    Enhances queries with educational patterns and persona context.
    """

    def __init__(self, context_provider: IEducationalContextProvider = None):
        """Initialize with educational context provider."""
        self.context_provider = context_provider or DefaultEducationalContextProvider()
        logger.info("✅ EducationalQueryPreprocessor initialized")

    def preprocess(self, query: str, context: QueryContext) -> ProcessedQuery:
        """Preprocess and enhance a query with educational context."""
        original_query = query
        enhanced_query = query.lower()
        enhancements_applied = []

        logger.debug(f"🔍 Preprocessing query for persona '{context.persona}': '{query[:100]}...'")

        # Apply educational pattern enhancement
        educational_patterns = self.context_provider.get_educational_patterns()
        
        for pattern, enhancement in educational_patterns.items():
            if pattern in enhanced_query:
                enhanced_query = f"{original_query} {enhancement}"
                enhancements_applied.append(f"pattern:{pattern}")
                logger.debug(f"🔍 Applied pattern '{pattern}' -> '{enhancement}'")
                break  # Only apply first match to avoid over-enhancement

        # Apply persona-specific context
        persona_context = self.context_provider.get_persona_context(context.persona)
        if persona_context:
            enhanced_query = f"{enhanced_query} {persona_context}"
            enhancements_applied.append(f"persona:{context.persona}")
            logger.debug(f"🔍 Added persona context for '{context.persona}': '{persona_context}'")

        # Calculate confidence based on enhancements applied
        confidence = self._calculate_confidence(enhancements_applied, query)

        # Use enhanced query if improvements were made, otherwise original
        final_query = enhanced_query if enhanced_query != original_query else original_query

        if enhancements_applied:
            logger.info(f"🔍 Query enhanced: '{original_query[:50]}...' -> applied {len(enhancements_applied)} enhancements")
        else:
            logger.info(f"🔍 Query not enhanced - no matching patterns: '{query[:50]}...'")

        return ProcessedQuery(
            original_query=original_query,
            processed_query=final_query,
            enhancements_applied=enhancements_applied,
            confidence=confidence,
            context_used=context
        )

    def _calculate_confidence(self, enhancements: List[str], query: str) -> float:
        """Calculate confidence score based on applied enhancements."""
        base_confidence = 0.5
        
        # Boost confidence for each enhancement type
        pattern_boost = 0.2 if any(e.startswith("pattern:") for e in enhancements) else 0
        persona_boost = 0.2 if any(e.startswith("persona:") for e in enhancements) else 0
        
        # Slight boost for longer queries (more context)
        length_boost = min(0.1, len(query.split()) * 0.01)
        
        return min(1.0, base_confidence + pattern_boost + persona_boost + length_boost)


class SynonymQueryExpander(IQueryExpander):
    """
    Query expander using synonyms and contextual terms.
    Follows Single Responsibility Principle.
    """

    def __init__(self, synonym_provider: ISynonymProvider = None):
        """Initialize with synonym provider."""
        self.synonym_provider = synonym_provider or EducationalSynonymProvider()
        logger.info("✅ SynonymQueryExpander initialized")

    def expand(self, query: str, max_expansions: int = 2) -> str:
        """Expand query with synonyms and contextual terms."""
        expanded_terms = []
        query_lower = query.lower()
        words = query_lower.split()

        logger.debug(f"🔍 Expanding query: '{query}' (max_expansions: {max_expansions})")

        # Find terms with synonyms
        for word in words:
            if self.synonym_provider.has_synonyms(word):
                synonyms = self.synonym_provider.get_synonyms(word)
                selected_synonyms = synonyms[:max_expansions]
                expanded_terms.extend(selected_synonyms)
                logger.debug(f"🔍 Expanded '{word}' with synonyms: {selected_synonyms}")

            if self.synonym_provider.has_contextual_terms(word):
                contextual = self.synonym_provider.get_contextual_terms(word)
                selected_contextual = contextual[:max_expansions]
                expanded_terms.extend(selected_contextual)
                logger.debug(f"🔍 Added contextual terms for '{word}': {selected_contextual}")

        if expanded_terms:
            expanded_query = f"{query} {' '.join(expanded_terms)}"
            logger.info(f"🔍 Query expansion: '{query}' -> '{expanded_query[:100]}...'")
            return expanded_query
        else:
            logger.info(f"🔍 No expansion applied for: '{query[:50]}...'")
            return query


class CompositeQueryProcessor:
    """
    Composite processor that combines preprocessing and expansion.
    Orchestrates the query enhancement pipeline.
    """

    def __init__(
        self,
        preprocessor: IQueryPreprocessor = None,
        expander: IQueryExpander = None
    ):
        """Initialize with preprocessor and expander."""
        self.preprocessor = preprocessor or EducationalQueryPreprocessor()
        self.expander = expander or SynonymQueryExpander()
        logger.info("✅ CompositeQueryProcessor initialized")

    def process_query(self, query: str, context: QueryContext, enable_expansion: bool = True) -> ProcessedQuery:
        """
        Process query through full enhancement pipeline.
        
        Args:
            query: Original query
            context: Query context with persona and preferences
            enable_expansion: Whether to apply synonym expansion
            
        Returns:
            Fully processed query with all enhancements
        """
        # Step 1: Preprocess with educational patterns
        processed = self.preprocessor.preprocess(query, context)
        
        # Step 2: Expand with synonyms if enabled
        if enable_expansion:
            expanded_query = self.expander.expand(processed.processed_query)
            if expanded_query != processed.processed_query:
                processed.enhancements_applied.append("synonym_expansion")
                processed = ProcessedQuery(
                    original_query=processed.original_query,
                    processed_query=expanded_query,
                    enhancements_applied=processed.enhancements_applied,
                    confidence=min(1.0, processed.confidence + 0.1),  # Slight boost for expansion
                    context_used=processed.context_used
                )

        logger.info(f"🔍 Query processing complete: {len(processed.enhancements_applied)} enhancements applied")
        return processed

    def get_processing_stats(self) -> dict:
        """Get statistics about processing capabilities."""
        return {
            "preprocessor": type(self.preprocessor).__name__,
            "expander": type(self.expander).__name__,
            "features": {
                "educational_patterns": True,
                "persona_context": True,
                "synonym_expansion": True,
                "contextual_terms": True
            }
        }
