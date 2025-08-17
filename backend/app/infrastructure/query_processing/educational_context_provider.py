"""
Educational context provider implementation.
Provides educational patterns and persona-specific context.
"""
import logging
from typing import Dict

from app.domain.interfaces.query_processing_interfaces import IEducationalContextProvider
from app.domain.config.cross_lingual_config import EducationalContext

logger = logging.getLogger(__name__)


class DefaultEducationalContextProvider(IEducationalContextProvider):
    """
    Default implementation of educational context provider.
    Uses predefined patterns and persona contexts.
    """

    def __init__(self):
        """Initialize with predefined educational patterns."""
        self._educational_patterns = EducationalContext.EDUCATIONAL_PATTERNS
        self._persona_context = EducationalContext.PERSONA_CONTEXT
        
        logger.info("✅ DefaultEducationalContextProvider initialized")

    def get_educational_patterns(self) -> Dict[str, str]:
        """Get educational query patterns and their enhancements."""
        return self._educational_patterns.copy()

    def get_persona_context(self, persona: str) -> str:
        """Get context enhancement for a specific persona."""
        return self._persona_context.get(persona, self._persona_context.get('elev', ''))


class AdaptiveEducationalContextProvider(IEducationalContextProvider):
    """
    Adaptive educational context provider that can learn and evolve.
    Future enhancement for ML-based context adaptation.
    """

    def __init__(self, base_provider: IEducationalContextProvider = None):
        """Initialize with optional base provider."""
        self.base_provider = base_provider or DefaultEducationalContextProvider()
        self._custom_patterns = {}
        self._custom_persona_context = {}
        
        logger.info("✅ AdaptiveEducationalContextProvider initialized")

    def get_educational_patterns(self) -> Dict[str, str]:
        """Get combined base and custom patterns."""
        patterns = self.base_provider.get_educational_patterns()
        patterns.update(self._custom_patterns)
        return patterns

    def get_persona_context(self, persona: str) -> str:
        """Get context with custom adaptations."""
        # Check custom context first
        if persona in self._custom_persona_context:
            return self._custom_persona_context[persona]
        
        return self.base_provider.get_persona_context(persona)

    def add_custom_pattern(self, pattern: str, enhancement: str) -> None:
        """Add a custom educational pattern."""
        self._custom_patterns[pattern] = enhancement
        logger.info(f"Added custom pattern: '{pattern}' -> '{enhancement}'")

    def add_custom_persona_context(self, persona: str, context: str) -> None:
        """Add custom context for a persona."""
        self._custom_persona_context[persona] = context
        logger.info(f"Added custom context for persona: '{persona}'")

    def get_pattern_usage_stats(self) -> Dict[str, int]:
        """Get statistics about pattern usage (future ML feature)."""
        # Placeholder for future ML-based pattern optimization
        return {
            "total_patterns": len(self.get_educational_patterns()),
            "custom_patterns": len(self._custom_patterns),
            "base_patterns": len(self.base_provider.get_educational_patterns())
        }
