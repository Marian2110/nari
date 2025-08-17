"""
Factory pattern for creating translation services.
Follows SOLID principles - Single Responsibility and Dependency Inversion.
"""
import logging
from typing import Protocol, runtime_checkable

from app.domain.interfaces.translation_interfaces import (
    ITranslator, ILanguageDetector, ICacheManager
)
from app.domain.config.cross_lingual_config import (
    CrossLingualSystemConfig, CacheConfiguration, TranslationConfiguration
)
from app.infrastructure.translation.language_detector import RuleBasedLanguageDetector
from app.infrastructure.translation.translation_cache import InMemoryTranslationCache
from app.infrastructure.translation.azure_translator import AzureOpenAITranslator

logger = logging.getLogger(__name__)


@runtime_checkable
class ITranslationServiceFactory(Protocol):
    """Factory interface for creating translation services."""
    
    def create_language_detector(self) -> ILanguageDetector:
        """Create a language detector instance."""
        ...
    
    def create_translator(self) -> ITranslator:
        """Create a translator instance.""" 
        ...
    
    def create_cache_manager(self) -> ICacheManager:
        """Create a cache manager instance."""
        ...


class DefaultTranslationServiceFactory:
    """
    Default implementation of translation service factory.
    Creates services with default configurations.
    """
    
    def __init__(self, config: CrossLingualSystemConfig = CrossLingualSystemConfig()):
        """
        Initialize the factory with configuration.
        
        Args:
            config: System configuration
        """
        self.config = config
        logger.info("✅ DefaultTranslationServiceFactory initialized")
    
    def create_language_detector(self) -> ILanguageDetector:
        """Create a rule-based language detector."""
        return RuleBasedLanguageDetector()
    
    def create_translator(self) -> ITranslator:
        """Create an Azure OpenAI translator."""
        return AzureOpenAITranslator(self.config.translation_config)
    
    def create_cache_manager(self) -> ICacheManager:
        """Create an in-memory cache manager.""" 
        return InMemoryTranslationCache(self.config.cache_config)


class TranslationServiceBuilder:
    """
    Builder pattern for creating configured translation services.
    Allows flexible configuration of individual components.
    """
    
    def __init__(self):
        """Initialize the builder."""
        self._language_detector: ILanguageDetector = None
        self._translator: ITranslator = None
        self._cache_manager: ICacheManager = None
        self._config = CrossLingualSystemConfig()
    
    def with_language_detector(self, detector: ILanguageDetector) -> 'TranslationServiceBuilder':
        """Set a custom language detector."""
        self._language_detector = detector
        return self
    
    def with_translator(self, translator: ITranslator) -> 'TranslationServiceBuilder':
        """Set a custom translator."""
        self._translator = translator
        return self
    
    def with_cache_manager(self, cache_manager: ICacheManager) -> 'TranslationServiceBuilder':
        """Set a custom cache manager."""
        self._cache_manager = cache_manager
        return self
    
    def with_config(self, config: CrossLingualSystemConfig) -> 'TranslationServiceBuilder':
        """Set custom configuration."""
        self._config = config
        return self
    
    def build_components(self) -> tuple[ILanguageDetector, ITranslator, ICacheManager]:
        """
        Build and return all translation components.
        Uses defaults for components that weren't explicitly set.
        
        Returns:
            Tuple of (language_detector, translator, cache_manager)
        """
        factory = DefaultTranslationServiceFactory(self._config)
        
        language_detector = self._language_detector or factory.create_language_detector()
        translator = self._translator or factory.create_translator()
        cache_manager = self._cache_manager or factory.create_cache_manager()
        
        logger.info("🏗️ Translation service components built successfully")
        return language_detector, translator, cache_manager
