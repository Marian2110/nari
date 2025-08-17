"""
Cross-Lingual Service - Refactored following SOLID principles.
Orchestrates translation components without implementing the details.
"""
import logging
from typing import List, Optional

from app.domain.interfaces.translation_interfaces import (
    ITranslator, ILanguageDetector, ICacheManager, ICrossLingualSearchEngine,
    Language, TranslationResult, QueryVariant
)
from app.domain.config.cross_lingual_config import CrossLingualSystemConfig
from app.application.factories.translation_factory import DefaultTranslationServiceFactory

logger = logging.getLogger(__name__)


class CrossLingualService(ICrossLingualSearchEngine):
    """
    Cross-lingual search service that orchestrates translation components.
    
    Follows SOLID principles:
    - SRP: Only orchestrates, doesn't implement translation logic
    - OCP: Open for extension through dependency injection
    - LSP: Can be substituted with other implementations
    - ISP: Uses focused interfaces
    - DIP: Depends on abstractions, not concretions
    """

    def __init__(
        self,
        language_detector: ILanguageDetector,
        translator: ITranslator,
        cache_manager: ICacheManager,
        config: CrossLingualSystemConfig = CrossLingualSystemConfig()
    ):
        """
        Initialize the cross-lingual service with injected dependencies.
        
        Args:
            language_detector: Service for detecting text language
            translator: Service for translating text
            cache_manager: Service for caching translations
            config: Configuration for the cross-lingual system
        """
        self.language_detector = language_detector
        self.translator = translator
        self.cache_manager = cache_manager
        self.config = config
        
        logger.info("✅ CrossLingualService initialized with dependency injection")

    @classmethod
    def create_default(cls, config: CrossLingualSystemConfig = CrossLingualSystemConfig()) -> 'CrossLingualService':
        """
        Factory method to create service with default implementations.
        
        Args:
            config: System configuration
            
        Returns:
            Configured CrossLingualService instance
        """
        factory = DefaultTranslationServiceFactory(config)
        
        return cls(
            language_detector=factory.create_language_detector(),
            translator=factory.create_translator(), 
            cache_manager=factory.create_cache_manager(),
            config=config
        )

    def detect_language(self, text: str) -> Language:
        """Detect the primary language of text."""
        return self.language_detector.detect_language(text)

    async def translate_with_cache(
        self, 
        text: str, 
        target_language: Language, 
        context: Optional[str] = None
    ) -> TranslationResult:
        """
        Translate text with caching support.
        
        Args:
            text: Text to translate
            target_language: Target language
            context: Optional context for translation
            
        Returns:
            Translation result
        """
        # Create cache key
        cache_key = self.cache_manager.create_cache_key(text, target_language, context)
        
        # Check cache first
        cached_result = self.cache_manager.get(cache_key)
        if cached_result:
            logger.info(f"🔄 Translation cache hit for: '{text[:30]}...'")
            
            # Return cached result as TranslationResult
            source_language = Language.ENGLISH if target_language == Language.ROMANIAN else Language.ROMANIAN
            return TranslationResult(
                original_text=text,
                translated_text=cached_result,
                source_language=source_language,
                target_language=target_language,
                confidence=0.9,
                source="cache"
            )
        
        # Perform translation
        result = await self.translator.translate(text, target_language, context)
        
        # Cache successful translation
        if result.source != "fallback":
            self.cache_manager.set(cache_key, result.translated_text)
        
        return result

    async def create_query_variants(
        self, 
        original_query: str, 
        persona: str = "elev"
    ) -> List[QueryVariant]:
        """
        Create multiple variants of a query for cross-lingual search.
        
        Args:
            original_query: The original search query
            persona: User persona for context
            
        Returns:
            List of query variants with weights and priorities
        """
        variants = []
        detected_lang = self.detect_language(original_query)
        
        logger.info(f"🔍 Creating cross-lingual variants for '{original_query[:30]}...' (detected: {detected_lang.value})")
        
        # 1. Original query - always first priority
        variants.append(QueryVariant(
            query=original_query,
            language=detected_lang,
            variant_type="original",
            weight=self.config.cross_lingual_weights.original_query,
            priority=1
        ))
        
        # 2. Translation to other language
        await self._add_translated_variants(variants, original_query, detected_lang, persona)
        
        # 3. Simplified variant for complex queries
        await self._add_simplified_variant(variants, original_query, detected_lang, persona)
        
        # Sort by priority
        variants.sort(key=lambda x: x.priority)
        
        logger.info(f"🔍 Generated {len(variants)} cross-lingual query variants")
        return variants

    async def _add_translated_variants(
        self, 
        variants: List[QueryVariant], 
        original_query: str, 
        detected_lang: Language, 
        persona: str
    ) -> None:
        """Add translated variants based on detected language."""
        weights = self.config.cross_lingual_weights
        
        if detected_lang == Language.ROMANIAN:
            # Translate to English
            result = await self.translate_with_cache(original_query, Language.ENGLISH, persona)
            if result.translated_text != original_query:
                variants.append(QueryVariant(
                    query=result.translated_text,
                    language=Language.ENGLISH,
                    variant_type="translated",
                    weight=weights.translated_query,
                    priority=2
                ))
                
        elif detected_lang == Language.ENGLISH:
            # Translate to Romanian
            result = await self.translate_with_cache(original_query, Language.ROMANIAN, persona)
            if result.translated_text != original_query:
                variants.append(QueryVariant(
                    query=result.translated_text,
                    language=Language.ROMANIAN,
                    variant_type="translated",
                    weight=weights.translated_query,
                    priority=2
                ))
                
        elif detected_lang in [Language.MIXED, Language.UNKNOWN]:
            # Try both translations for ambiguous queries
            await self._add_both_translations(variants, original_query, persona, weights)

    async def _add_both_translations(
        self, 
        variants: List[QueryVariant], 
        original_query: str, 
        persona: str, 
        weights
    ) -> None:
        """Add both English and Romanian translations for mixed/unknown queries."""
        # English translation
        en_result = await self.translate_with_cache(original_query, Language.ENGLISH, persona)
        if en_result.translated_text != original_query:
            variants.append(QueryVariant(
                query=en_result.translated_text,
                language=Language.ENGLISH,
                variant_type="translated_en",
                weight=weights.mixed_language_translation,
                priority=2
            ))
        
        # Romanian translation
        ro_result = await self.translate_with_cache(original_query, Language.ROMANIAN, persona)
        if ro_result.translated_text != original_query:
            variants.append(QueryVariant(
                query=ro_result.translated_text,
                language=Language.ROMANIAN,
                variant_type="translated_ro",
                weight=weights.mixed_language_translation,
                priority=3
            ))

    async def _add_simplified_variant(
        self, 
        variants: List[QueryVariant], 
        original_query: str, 
        detected_lang: Language, 
        persona: str
    ) -> None:
        """Add simplified variant for complex queries."""
        word_threshold = self.config.query_processing_config.complex_query_word_threshold
        
        if len(original_query.split()) > word_threshold:
            try:
                simplified = await self._simplify_query(original_query, detected_lang, persona)
                if simplified != original_query and len(simplified) > 3:
                    variants.append(QueryVariant(
                        query=simplified,
                        language=detected_lang,
                        variant_type="simplified",
                        weight=self.config.cross_lingual_weights.simplified_query,
                        priority=4
                    ))
            except Exception as e:
                logger.warning(f"Query simplification failed: {e}")

    async def _simplify_query(self, query: str, language: Language, persona: str) -> str:
        """Simplify a complex query using the translator."""
        if language == Language.ROMANIAN:
            context = f"Simplifică această întrebare educațională românească la esența ei: \"{query}\""
        else:
            context = f"Simplify this English educational query to its core meaning: \"{query}\""
        
        # Use translator to simplify (treating it as a special translation task)
        result = await self.translator.translate(context, language, persona)
        return result.translated_text if result.translated_text else query

    def calculate_adjusted_score(
        self, 
        original_score: float, 
        query_variant: QueryVariant,
        match_language: Optional[Language] = None
    ) -> float:
        """
        Calculate adjusted score for cross-lingual matches.
        
        Args:
            original_score: Original similarity score
            query_variant: The query variant used for search
            match_language: Language of the matched document
            
        Returns:
            Adjusted score
        """
        weights = self.config.cross_lingual_weights
        adjusted_score = original_score * query_variant.weight
        
        # Bonus for same-language matches
        if match_language and match_language == query_variant.language:
            adjusted_score *= weights.same_language_bonus
        
        # Penalty for simplified queries
        if query_variant.variant_type == "simplified":
            adjusted_score *= weights.simplification_penalty
        
        return min(adjusted_score, 1.0)  # Cap at 1.0

    def cleanup_cache(self) -> int:
        """Clean up expired cache entries."""
        if hasattr(self.cache_manager, 'cleanup_expired'):
            return self.cache_manager.cleanup_expired()
        return 0

    def get_cache_stats(self) -> dict:
        """Get cache statistics."""
        if hasattr(self.cache_manager, 'get_stats'):
            return self.cache_manager.get_stats()
        return {}
