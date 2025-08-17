"""
Enhanced RAG Service - Refactored using SOLID principles.
Uses composition of focused services instead of monolithic approach.
"""
import logging
from typing import Dict, List, Any, Optional
from dataclasses import dataclass

from app.domain.interfaces.query_processing_interfaces import (
    IResultFilter, IContextBuilder, SearchResult, QueryContext, SearchMethod
)
from app.domain.interfaces.translation_interfaces import ICrossLingualSearchEngine
from app.domain.config.cross_lingual_config import CrossLingualSystemConfig
from app.application.factories.unified_service_factory import UnifiedServiceFactory
from app.infrastructure.query_processing.query_processors import CompositeQueryProcessor
from app.infrastructure.search.search_strategies import SearchStrategyFactory

logger = logging.getLogger(__name__)


@dataclass
class RAGRequest:
    """Value object for RAG requests"""
    query: str
    persona: str = "elev"
    recent_chat: Optional[List[str]] = None
    last_citations: Optional[List[str]] = None
    use_cross_lingual: bool = True
    search_method: SearchMethod = SearchMethod.VECTOR_ONLY
    max_results: int = 8


@dataclass
class RAGResponse:
    """Value object for RAG responses"""
    has_context: bool
    context: str
    sources: List[Dict[str, Any]]
    processing_info: Dict[str, Any]
    no_context_message: Optional[str] = None


class AdvancedResultFilter(IResultFilter):
    """Advanced result filtering with cross-lingual support"""
    
    def __init__(self, config: CrossLingualSystemConfig):
        """Initialize with configuration"""
        self.config = config
        logger.info("✅ AdvancedResultFilter initialized")
    
    def filter_results(self, results: List[SearchResult], query: str) -> List[SearchResult]:
        """Apply advanced filtering rules"""
        if not results:
            return results
            
        logger.info(f"🔍 Filtering {len(results)} search results")
        
        # Sort by score descending
        sorted_results = sorted(results, key=lambda x: x.score, reverse=True)
        
        # Apply margin rule for ambiguity detection
        margin_filtered = self._apply_margin_rule(sorted_results)
        
        # Apply adaptive thresholds
        threshold_filtered = self._apply_adaptive_threshold(margin_filtered)
        
        # Quality-based filtering
        final_filtered = self._apply_quality_filter(threshold_filtered)
        
        logger.info(f"🔍 Filtering complete: {len(results)} -> {len(final_filtered)} results")
        return final_filtered
    
    def _apply_margin_rule(self, results: List[SearchResult]) -> List[SearchResult]:
        """Apply margin rule to detect ambiguous results"""
        if len(results) < 2:
            return results
        
        margin_threshold = self.config.similarity_thresholds.margin_threshold
        top_score = results[0].score
        second_score = results[1].score
        margin = top_score - second_score
        
        if margin < margin_threshold:
            # Check for high confidence results
            high_confidence_threshold = self.config.similarity_thresholds.high_confidence
            high_confidence = [r for r in results if r.score >= high_confidence_threshold]
            
            if high_confidence:
                logger.info(f"🎯 Small margin but high confidence results available")
                return high_confidence
            else:
                logger.warning(f"🎯 Ambiguous results detected (margin: {margin:.3f})")
                return []
        
        return results
    
    def _apply_adaptive_threshold(self, results: List[SearchResult]) -> List[SearchResult]:
        """Apply adaptive thresholds based on search method"""
        if not results:
            return results
        
        # Determine if we have cross-lingual results
        has_cross_lingual = any(
            r.search_method != SearchMethod.VECTOR_ONLY or 
            'cross_lingual' in str(r.metadata) 
            for r in results
        )
        
        if has_cross_lingual:
            threshold = self.config.similarity_thresholds.cross_lingual_threshold
            logger.info(f"🌐 Using cross-lingual threshold: {threshold}")
        else:
            threshold = self.config.similarity_thresholds.base_threshold
            logger.info(f"🔍 Using standard threshold: {threshold}")
        
        filtered = [r for r in results if r.score >= threshold]
        
        if not filtered and results:
            max_score = max(r.score for r in results)
            logger.warning(f"⚠️ No results above threshold. Max score: {max_score:.3f}")
        
        return filtered
    
    def _apply_quality_filter(self, results: List[SearchResult]) -> List[SearchResult]:
        """Apply quality-based filtering"""
        if len(results) <= 1:
            return results
        
        high_confidence_threshold = self.config.similarity_thresholds.high_confidence
        high_quality = [r for r in results if r.score >= high_confidence_threshold]
        
        if high_quality:
            logger.info(f"🏆 Using {len(high_quality)} high-quality results")
            return high_quality
        
        return results


class IntelligentContextBuilder(IContextBuilder):
    """Intelligent context builder with token management"""
    
    def build_context(self, results: List[SearchResult], max_tokens: int = 3000) -> str:
        """Build intelligent context from results"""
        if not results:
            return ""
        
        logger.info(f"📏 Building context from {len(results)} results (max_tokens: {max_tokens})")
        
        # Sort by score for best results first
        sorted_results = sorted(results, key=lambda x: x.score, reverse=True)
        
        context_parts = []
        estimated_tokens = 0
        truncated_count = 0
        
        for result in sorted_results:
            doc_header = f"Document: {result.source}\nContent: "
            
            # Rough token estimation (4 chars = 1 token for Romanian)
            content_tokens = len(result.content) // 4
            header_tokens = len(doc_header) // 4
            total_tokens = content_tokens + header_tokens
            
            if estimated_tokens + total_tokens > max_tokens:
                # Try to fit truncated version
                remaining_tokens = max_tokens - estimated_tokens - header_tokens
                
                if remaining_tokens > 100:  # Only if meaningful space left
                    truncated_content = result.content[:remaining_tokens * 4] + "..."
                    context_parts.append(f"{doc_header}{truncated_content}")
                    truncated_count += 1
                    logger.info("📏 Truncated document to fit token limit")
                
                break
            
            context_parts.append(f"{doc_header}{result.content}")
            estimated_tokens += total_tokens
        
        final_context = "\n\n".join(context_parts)
        
        logger.info(f"📏 Context built: {len(context_parts)} chunks, ~{estimated_tokens} tokens, {truncated_count} truncated")
        
        return final_context


class EnhancedRAGService:
    """
    Enhanced RAG Service using SOLID principles and composition.
    
    Follows SOLID principles:
    - SRP: Orchestrates RAG workflow, doesn't implement details
    - OCP: Extensible through strategy injection
    - LSP: Can be substituted with other RAG implementations
    - ISP: Uses focused interfaces
    - DIP: Depends on abstractions, not concrete classes
    """

    def __init__(
        self,
        service_factory: UnifiedServiceFactory,
        document_service,  # DocumentQueryService dependency
        config: CrossLingualSystemConfig = None
    ):
        """
        Initialize with dependency injection.
        
        Args:
            service_factory: Factory for creating service components
            document_service: Document query service for search operations
            config: System configuration
        """
        self.service_factory = service_factory
        self.document_service = document_service
        self.config = config or CrossLingualSystemConfig()
        
        # Set document service in factory for search strategies
        self.service_factory.set_document_service(document_service)
        
        # Initialize core components
        self.cross_lingual_service = service_factory.create_cross_lingual_service()
        self.query_processor = service_factory.create_query_processor()
        self.result_filter = AdvancedResultFilter(self.config)
        self.context_builder = IntelligentContextBuilder()
        
        # Configuration
        self.no_context_message = "Nu am suficiente informații pentru a răspunde la această întrebare. Te rog să reformulezi întrebarea sau să încerci o altă întrebare legată de subiectele educaționale pe care le cunosc."
        
        logger.info("✅ EnhancedRAGService initialized with dependency injection")

    async def enhance_prompt_with_context(
        self, 
        request: RAGRequest
    ) -> RAGResponse:
        """
        Enhanced prompt enhancement with cross-lingual support.
        
        Args:
            request: RAG request with query and options
            
        Returns:
            RAG response with context and metadata
        """
        logger.info(f"🤖 RAG: Starting enhanced processing for: '{request.query[:50]}...'")
        
        try:
            if request.use_cross_lingual:
                return await self._process_cross_lingual_request(request)
            else:
                return await self._process_standard_request(request)
                
        except Exception as e:
            logger.error(f"❌ RAG processing failed: {e}")
            return RAGResponse(
                has_context=False,
                context="",
                sources=[],
                processing_info={"error": str(e)},
                no_context_message=self.no_context_message
            )

    async def _process_cross_lingual_request(self, request: RAGRequest) -> RAGResponse:
        """Process request with cross-lingual capabilities"""
        logger.info("🌐 Processing with cross-lingual support")
        
        # Create query context
        context = QueryContext(
            persona=request.persona,
            recent_chat=request.recent_chat,
            last_citations=request.last_citations
        )
        
        # Process query with enhancements
        processed = self.query_processor.process_query(request.query, context)
        
        # Generate cross-lingual query variants
        query_variants = await self.cross_lingual_service.create_query_variants(
            request.query, request.persona
        )
        
        # Execute searches for all variants
        all_results = []
        query_info = {}
        
        for variant in query_variants:
            try:
                # Create search strategy
                strategy = self.service_factory.create_search_strategy(request.search_method)
                
                # Execute search
                variant_results = await strategy.search(variant.query, request.max_results)
                
                # Adjust scores for cross-lingual matching
                for result in variant_results:
                    adjusted_score = self.cross_lingual_service.calculate_adjusted_score(
                        result.score, variant
                    )
                    result.score = adjusted_score
                    result.metadata.update({
                        'query_variant': variant.variant_type,
                        'query_language': variant.language.value,
                        'original_score': result.score
                    })
                
                all_results.extend(variant_results)
                query_info[variant.query] = {
                    'type': variant.variant_type,
                    'results': len(variant_results)
                }
                
            except Exception as e:
                logger.warning(f"Search variant failed: {variant.query[:30]}... - {e}")
                continue
        
        # Deduplicate results
        deduplicated_results = self._deduplicate_results(all_results)
        
        # Filter results
        filtered_results = self.result_filter.filter_results(deduplicated_results, request.query)
        
        if not filtered_results:
            logger.info("🔍 No results passed filtering")
            return RAGResponse(
                has_context=False,
                context="",
                sources=[],
                processing_info={
                    "method": "cross_lingual",
                    "query_variants": len(query_variants),
                    "raw_results": len(all_results),
                    "filtered_results": 0,
                    "query_info": query_info
                },
                no_context_message=self.no_context_message
            )
        
        # Build context
        context = self.context_builder.build_context(
            filtered_results, 
            self.config.query_processing_config.max_context_tokens
        )
        
        # Extract sources
        sources = self._extract_sources(filtered_results)
        
        logger.info(f"🌐 Cross-lingual processing complete: {len(sources)} sources")
        
        return RAGResponse(
            has_context=True,
            context=context,
            sources=sources,
            processing_info={
                "method": "cross_lingual",
                "query_variants": len(query_variants),
                "raw_results": len(all_results),
                "filtered_results": len(filtered_results),
                "query_enhancements": processed.enhancements_applied,
                "query_info": query_info
            }
        )

    async def _process_standard_request(self, request: RAGRequest) -> RAGResponse:
        """Process standard (non-cross-lingual) request"""
        logger.info("🔍 Processing with standard search")
        
        # Create search strategy
        strategy = self.service_factory.create_search_strategy(request.search_method)
        
        # Execute search
        results = await strategy.search(request.query, request.max_results)
        
        # Filter results
        filtered_results = self.result_filter.filter_results(results, request.query)
        
        if not filtered_results:
            return RAGResponse(
                has_context=False,
                context="",
                sources=[],
                processing_info={
                    "method": "standard",
                    "raw_results": len(results),
                    "filtered_results": 0
                },
                no_context_message=self.no_context_message
            )
        
        # Build context
        context = self.context_builder.build_context(
            filtered_results,
            self.config.query_processing_config.max_context_tokens
        )
        
        # Extract sources
        sources = self._extract_sources(filtered_results)
        
        return RAGResponse(
            has_context=True,
            context=context,
            sources=sources,
            processing_info={
                "method": "standard",
                "raw_results": len(results),
                "filtered_results": len(filtered_results)
            }
        )

    def _deduplicate_results(self, results: List[SearchResult]) -> List[SearchResult]:
        """Deduplicate results based on content similarity"""
        if not results:
            return results
        
        unique_results = {}
        
        for result in results:
            key = f"{result.source}_{hash(result.content)}"
            
            # Keep result with highest score
            if key not in unique_results or result.score > unique_results[key].score:
                unique_results[key] = result
        
        deduplicated = list(unique_results.values())
        
        if len(deduplicated) != len(results):
            logger.info(f"🔄 Deduplicated {len(results)} -> {len(deduplicated)} results")
        
        return deduplicated

    def _extract_sources(self, results: List[SearchResult]) -> List[Dict[str, Any]]:
        """Extract unique sources from results"""
        sources = []
        seen_sources = set()
        
        for result in results:
            if result.source not in seen_sources:
                sources.append({
                    "filename": result.source,
                    "content": result.content,
                    "score": result.score,
                    "metadata": result.metadata
                })
                seen_sources.add(result.source)
        
        return sources

    def format_enhanced_prompt(
        self, 
        original_system_prompt: str, 
        rag_response: RAGResponse
    ) -> str:
        """Format enhanced system prompt with context"""
        if not rag_response.has_context:
            return original_system_prompt
        
        enhanced_prompt = f"{original_system_prompt}\n\n" \
                          f"INSTRUCȚIUNI STRICTE: Folosește EXCLUSIV sursele de mai jos. " \
                          f"Dacă nu există informație relevantă, spune explicit «Nu am informații relevante» — " \
                          f"nu specula și nu extinde informații dincolo de ele.\n\n" \
                          f"SURSE DOCUMENTARE:\n{rag_response.context}\n\n" \
                          f"Citează sursa pentru fiecare afirmație în mod natural (ex: 'Conform [document],...'). " \
                          f"Răspunde doar pe baza informațiilor de mai sus - nu adăuga nimic din exterior."
        
        return enhanced_prompt


# Factory function for easy integration
def create_enhanced_rag_service(
    document_service, 
    config: CrossLingualSystemConfig = None
) -> EnhancedRAGService:
    """
    Factory function to create EnhancedRAGService with all dependencies.
    
    Args:
        document_service: Document query service
        config: Optional system configuration
        
    Returns:
        Configured EnhancedRAGService instance
    """
    factory = UnifiedServiceFactory(config)
    return EnhancedRAGService(factory, document_service, config)
