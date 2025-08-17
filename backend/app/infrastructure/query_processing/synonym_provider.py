"""
Synonym provider implementation.
Provides synonyms and contextually related terms.
"""
import logging
from typing import List, Dict

from app.domain.interfaces.query_processing_interfaces import ISynonymProvider
from app.domain.config.cross_lingual_config import EducationalContext

logger = logging.getLogger(__name__)


class EducationalSynonymProvider(ISynonymProvider):
    """
    Educational domain-specific synonym provider.
    Uses predefined educational synonyms and contextual terms.
    """

    def __init__(self):
        """Initialize with educational synonyms and contextual terms."""
        self._educational_synonyms = EducationalContext.EDUCATIONAL_SYNONYMS
        self._contextual_terms = EducationalContext.CONTEXTUAL_TERMS
        
        # Create reverse lookup for efficiency
        self._term_to_synonyms = self._build_reverse_lookup()
        
        logger.info("✅ EducationalSynonymProvider initialized")

    def _build_reverse_lookup(self) -> Dict[str, List[str]]:
        """Build reverse lookup dictionary for faster synonym retrieval."""
        lookup = {}
        
        # Add main terms and their synonyms
        for term, synonyms in self._educational_synonyms.items():
            lookup[term.lower()] = synonyms
            # Also allow reverse lookup from synonyms to main term
            for synonym in synonyms:
                if synonym.lower() not in lookup:
                    lookup[synonym.lower()] = [term]
                else:
                    lookup[synonym.lower()].append(term)
        
        return lookup

    def get_synonyms(self, term: str) -> List[str]:
        """Get synonyms for a given term."""
        term_lower = term.lower()
        synonyms = self._term_to_synonyms.get(term_lower, [])
        
        logger.debug(f"Found {len(synonyms)} synonyms for '{term}': {synonyms[:3]}")
        return synonyms

    def get_contextual_terms(self, term: str) -> List[str]:
        """Get contextually related terms."""
        term_lower = term.lower()
        contextual = self._contextual_terms.get(term_lower, [])
        
        logger.debug(f"Found {len(contextual)} contextual terms for '{term}': {contextual[:3]}")
        return contextual

    def get_all_related_terms(self, term: str, max_terms: int = 5) -> List[str]:
        """Get both synonyms and contextual terms, limited by max_terms."""
        synonyms = self.get_synonyms(term)
        contextual = self.get_contextual_terms(term)
        
        # Combine and limit
        all_terms = synonyms + contextual
        return all_terms[:max_terms]

    def has_synonyms(self, term: str) -> bool:
        """Check if a term has available synonyms."""
        return len(self.get_synonyms(term)) > 0

    def has_contextual_terms(self, term: str) -> bool:
        """Check if a term has available contextual terms."""
        return len(self.get_contextual_terms(term)) > 0


class CombinedSynonymProvider(ISynonymProvider):
    """
    Combines multiple synonym providers for enhanced coverage.
    Follows Composite pattern for extensibility.
    """

    def __init__(self, providers: List[ISynonymProvider] = None):
        """Initialize with list of synonym providers."""
        self.providers = providers or [EducationalSynonymProvider()]
        logger.info(f"✅ CombinedSynonymProvider initialized with {len(self.providers)} providers")

    def get_synonyms(self, term: str) -> List[str]:
        """Get synonyms from all providers, deduplicated."""
        all_synonyms = set()
        
        for provider in self.providers:
            synonyms = provider.get_synonyms(term)
            all_synonyms.update(synonyms)
        
        return list(all_synonyms)

    def get_contextual_terms(self, term: str) -> List[str]:
        """Get contextual terms from all providers, deduplicated."""
        all_contextual = set()
        
        for provider in self.providers:
            contextual = provider.get_contextual_terms(term)
            all_contextual.update(contextual)
        
        return list(all_contextual)

    def add_provider(self, provider: ISynonymProvider) -> None:
        """Add a new synonym provider to the combination."""
        self.providers.append(provider)
        logger.info(f"Added synonym provider: {type(provider).__name__}")

    def get_coverage_stats(self) -> Dict[str, int]:
        """Get statistics about provider coverage."""
        return {
            "total_providers": len(self.providers),
            "provider_types": [type(p).__name__ for p in self.providers]
        }
