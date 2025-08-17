"""
Unified Service Factory for dependency injection.
Centralizes creation of all application services following SOLID principles.
"""
import logging
from typing import Optional, Protocol, runtime_checkable

from app.domain.interfaces.translation_interfaces import (
    ITranslator, ILanguageDetector, ICacheManager, ICrossLingualSearchEngine
)
from app.domain.interfaces.query_processing_interfaces import (
    IQueryPreprocessor, IQueryExpander, ISynonymProvider, IEducationalContextProvider,
    ISearchStrategy, SearchMethod
)
from app.domain.config.cross_lingual_config import CrossLingualSystemConfig

# Import implementations
from app.application.services.cross_lingual_service import CrossLingualService
from app.application.factories.translation_factory import DefaultTranslationServiceFactory
from app.infrastructure.query_processing.educational_context_provider import DefaultEducationalContextProvider
from app.infrastructure.query_processing.synonym_provider import EducationalSynonymProvider
from app.infrastructure.query_processing.query_processors import (
    EducationalQueryPreprocessor, SynonymQueryExpander, CompositeQueryProcessor
)
from app.infrastructure.search.search_strategies import SearchStrategyFactory

# Import document processing interfaces and implementations
from app.application.interfaces.document_processing import (
    IDocumentProcessor, IEmbeddingService, IBlobStorageService,
    IDocumentSearchService, IVectorStoreService, IDocumentManagementService,
    IDocumentStatisticsService
)
from app.application.services.document_processing.docling_document_processor import DoclingDocumentProcessor
from app.application.services.document_processing.azure_embedding_service import AzureOpenAIEmbeddingService
from app.application.services.document_processing.azure_blob_storage_service import AzureBlobStorageService
from app.application.services.document_processing.vector_document_search_service import VectorDocumentSearchService
from app.application.services.document_processing.postgres_vector_store_adapter import PostgresVectorStoreAdapter
from app.application.services.document_processing.document_management_service import DocumentManagementService
from app.infrastructure.database.postgres_vector_service import PostgresVectorStore

# Import LLM interfaces and implementations
from app.application.interfaces.llm_interfaces import ILLMService, ILLMServiceFactory
from app.application.services.llm.azure_openai_llm_service import AzureOpenAILLMService
from app.application.services.llm.openai_service_adapter import OpenAIServiceAdapter

logger = logging.getLogger(__name__)


@runtime_checkable
class IUnifiedServiceFactory(Protocol):
    """Protocol for unified service factory."""
    
    def create_cross_lingual_service(self) -> ICrossLingualSearchEngine:
        """Create cross-lingual search service."""
        ...
    
    def create_query_processor(self) -> CompositeQueryProcessor:
        """Create composite query processor."""
        ...
    
    def create_search_strategy(self, method: SearchMethod, **kwargs) -> ISearchStrategy:
        """Create search strategy."""
        ...


class UnifiedServiceFactory:
    """
    Unified factory for creating all application services.
    Implements dependency injection and service composition.
    """

    def __init__(self, config: CrossLingualSystemConfig = None, document_service=None):
        """
        Initialize factory with configuration and dependencies.
        
        Args:
            config: System configuration
            document_service: Document query service dependency
        """
        self.config = config or CrossLingualSystemConfig()
        self.document_service = document_service
        
        # Cache created services for singleton behavior
        self._service_cache = {}
        
        logger.info("✅ UnifiedServiceFactory initialized")

    def create_cross_lingual_service(self) -> ICrossLingualSearchEngine:
        """Create cross-lingual search service with all dependencies."""
        cache_key = "cross_lingual_service"
        
        if cache_key not in self._service_cache:
            translation_factory = DefaultTranslationServiceFactory(self.config)
            
            service = CrossLingualService(
                language_detector=translation_factory.create_language_detector(),
                translator=translation_factory.create_translator(),
                cache_manager=translation_factory.create_cache_manager(),
                config=self.config
            )
            
            self._service_cache[cache_key] = service
            logger.info("🏗️ Created cross-lingual service")
        
        return self._service_cache[cache_key]

    def create_educational_context_provider(self) -> IEducationalContextProvider:
        """Create educational context provider."""
        cache_key = "educational_context_provider"
        
        if cache_key not in self._service_cache:
            provider = DefaultEducationalContextProvider()
            self._service_cache[cache_key] = provider
            logger.info("🏗️ Created educational context provider")
        
        return self._service_cache[cache_key]

    def create_synonym_provider(self) -> ISynonymProvider:
        """Create synonym provider."""
        cache_key = "synonym_provider"
        
        if cache_key not in self._service_cache:
            provider = EducationalSynonymProvider()
            self._service_cache[cache_key] = provider
            logger.info("🏗️ Created synonym provider")
        
        return self._service_cache[cache_key]

    def create_query_preprocessor(self) -> IQueryPreprocessor:
        """Create query preprocessor."""
        cache_key = "query_preprocessor"
        
        if cache_key not in self._service_cache:
            context_provider = self.create_educational_context_provider()
            preprocessor = EducationalQueryPreprocessor(context_provider)
            self._service_cache[cache_key] = preprocessor
            logger.info("🏗️ Created query preprocessor")
        
        return self._service_cache[cache_key]

    def create_query_expander(self) -> IQueryExpander:
        """Create query expander."""
        cache_key = "query_expander"
        
        if cache_key not in self._service_cache:
            synonym_provider = self.create_synonym_provider()
            expander = SynonymQueryExpander(synonym_provider)
            self._service_cache[cache_key] = expander
            logger.info("🏗️ Created query expander")
        
        return self._service_cache[cache_key]

    def create_query_processor(self) -> CompositeQueryProcessor:
        """Create composite query processor with all dependencies."""
        cache_key = "query_processor"
        
        if cache_key not in self._service_cache:
            preprocessor = self.create_query_preprocessor()
            expander = self.create_query_expander()
            processor = CompositeQueryProcessor(preprocessor, expander)
            self._service_cache[cache_key] = processor
            logger.info("🏗️ Created composite query processor")
        
        return self._service_cache[cache_key]

    def create_search_strategy(self, method: SearchMethod, **kwargs) -> ISearchStrategy:
        """Create search strategy based on method."""
        if not self.document_service:
            raise ValueError("Document service required for search strategy creation")
        
        return SearchStrategyFactory.create_strategy(
            method, self.document_service, **kwargs
        )

    def create_default_search_strategy(self) -> ISearchStrategy:
        """Create default search strategy."""
        return self.create_search_strategy(SearchMethod.VECTOR_ONLY)

    # ==================== DOCUMENT PROCESSING SERVICES ====================

    def create_document_processor(self) -> IDocumentProcessor:
        """Create document processor using Docling."""
        cache_key = "document_processor"
        
        if cache_key not in self._service_cache:
            processor = DoclingDocumentProcessor()
            self._service_cache[cache_key] = processor
            logger.info("🏗️ Created Docling document processor")
        
        return self._service_cache[cache_key]

    def create_embedding_service(self) -> IEmbeddingService:
        """Create Azure OpenAI embedding service."""
        cache_key = "embedding_service"
        
        if cache_key not in self._service_cache:
            embedding_service = AzureOpenAIEmbeddingService()
            self._service_cache[cache_key] = embedding_service
            logger.info("🏗️ Created Azure OpenAI embedding service")
        
        return self._service_cache[cache_key]

    def create_vector_store(self) -> IVectorStoreService:
        """Create vector store service using PostgreSQL adapter."""
        cache_key = "vector_store"
        
        if cache_key not in self._service_cache:
            postgres_store = PostgresVectorStore()
            vector_store = PostgresVectorStoreAdapter(postgres_store)
            self._service_cache[cache_key] = vector_store
            logger.info("🏗️ Created PostgreSQL vector store adapter")
        
        return self._service_cache[cache_key]

    def create_blob_storage_service(self) -> IBlobStorageService:
        """Create Azure blob storage service."""
        cache_key = "blob_storage_service"
        
        if cache_key not in self._service_cache:
            blob_service = AzureBlobStorageService()
            self._service_cache[cache_key] = blob_service
            logger.info("🏗️ Created Azure blob storage service")
        
        return self._service_cache[cache_key]

    def create_document_search_service(self) -> IDocumentSearchService:
        """Create document search service with vector capabilities."""
        cache_key = "document_search_service"
        
        if cache_key not in self._service_cache:
            embedding_service = self.create_embedding_service()
            vector_store = self.create_vector_store()
            search_service = VectorDocumentSearchService(embedding_service, vector_store)
            self._service_cache[cache_key] = search_service
            logger.info("🏗️ Created vector document search service")
        
        return self._service_cache[cache_key]

    def create_document_management_service(self) -> IDocumentManagementService:
        """Create complete document management service with all dependencies."""
        cache_key = "document_management_service"
        
        if cache_key not in self._service_cache:
            document_processor = self.create_document_processor()
            embedding_service = self.create_embedding_service()
            vector_store = self.create_vector_store()
            search_service = self.create_document_search_service()
            blob_storage = self.create_blob_storage_service()
            
            management_service = DocumentManagementService(
                document_processor=document_processor,
                embedding_service=embedding_service,
                vector_store=vector_store,
                search_service=search_service,
                blob_storage=blob_storage
            )
            
            self._service_cache[cache_key] = management_service
            logger.info("🏗️ Created complete document management service with all dependencies")
        
        return self._service_cache[cache_key]

    # ==================== LLM SERVICES ====================

    def create_llm_service(self) -> ILLMService:
        """Create Azure OpenAI LLM service."""
        cache_key = "llm_service"
        
        if cache_key not in self._service_cache:
            llm_service = AzureOpenAILLMService()
            self._service_cache[cache_key] = llm_service
            logger.info("🏗️ Created Azure OpenAI LLM service")
        
        return self._service_cache[cache_key]

    def create_openai_service_adapter(self) -> OpenAIServiceAdapter:
        """Create OpenAI service adapter for backward compatibility."""
        cache_key = "openai_service_adapter"
        
        if cache_key not in self._service_cache:
            llm_service = self.create_llm_service()
            adapter = OpenAIServiceAdapter(llm_service)
            self._service_cache[cache_key] = adapter
            logger.info("🏗️ Created OpenAI service adapter with dependency injection")
        
        return self._service_cache[cache_key]

    def set_document_service(self, document_service) -> None:
        """Set document service dependency."""
        self.document_service = document_service
        # Clear search strategy cache since it depends on document service
        cache_keys_to_clear = [k for k in self._service_cache.keys() if 'search' in k]
        for key in cache_keys_to_clear:
            del self._service_cache[key]
        
        logger.info("📝 Document service dependency updated")

    def get_service_stats(self) -> dict:
        """Get statistics about created services."""
        return {
            "cached_services": len(self._service_cache),
            "service_types": list(self._service_cache.keys()),
            "config": {
                "cross_lingual_weights": self.config.cross_lingual_weights,
                "similarity_thresholds": self.config.similarity_thresholds,
                "cache_config": self.config.cache_config
            },
            "document_service_available": self.document_service is not None
        }

    def clear_cache(self) -> None:
        """Clear service cache - useful for testing."""
        cleared_count = len(self._service_cache)
        self._service_cache.clear()
        logger.info(f"🧹 Cleared {cleared_count} cached services")


class ServiceBuilder:
    """
    Builder for configuring service factory with custom dependencies.
    Allows flexible service composition.
    """

    def __init__(self):
        """Initialize builder."""
        self._config = CrossLingualSystemConfig()
        self._document_service = None
        self._custom_providers = {}

    def with_config(self, config: CrossLingualSystemConfig) -> 'ServiceBuilder':
        """Set custom configuration."""
        self._config = config
        return self

    def with_document_service(self, document_service) -> 'ServiceBuilder':
        """Set document service dependency."""
        self._document_service = document_service
        return self

    def with_custom_provider(self, interface_type: str, implementation) -> 'ServiceBuilder':
        """Add custom provider implementation."""
        self._custom_providers[interface_type] = implementation
        return self

    def build(self) -> UnifiedServiceFactory:
        """Build configured service factory."""
        factory = UnifiedServiceFactory(self._config, self._document_service)
        
        # Apply custom providers if any
        for provider_type, implementation in self._custom_providers.items():
            factory._service_cache[provider_type] = implementation
            logger.info(f"Applied custom provider: {provider_type}")
        
        logger.info("🏗️ Service factory built with custom configuration")
        return factory


# Global factory instance for application-wide use
_global_factory: Optional[UnifiedServiceFactory] = None


def get_global_service_factory() -> UnifiedServiceFactory:
    """Get or create global service factory instance."""
    global _global_factory
    
    if _global_factory is None:
        _global_factory = UnifiedServiceFactory()
        logger.info("🌍 Created global service factory")
    
    return _global_factory


def set_global_service_factory(factory: UnifiedServiceFactory) -> None:
    """Set custom global service factory."""
    global _global_factory
    _global_factory = factory
    logger.info("🌍 Updated global service factory")


def reset_global_service_factory() -> None:
    """Reset global service factory - useful for testing."""
    global _global_factory
    _global_factory = None
    logger.info("🌍 Reset global service factory")
