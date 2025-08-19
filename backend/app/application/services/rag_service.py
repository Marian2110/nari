"""
RAG (Retrieval Augmented Generation) service for enhancing LLM responses with document knowledge.
"""
import logging
from typing import Dict, Any

from app.application.services.document_processing_service import DocumentProcessingService
from app.application.services.document_query_service import DocumentQueryService
from app.application.services.cross_lingual_service import CrossLingualService
from app.core.config import settings
from app.core.cache import redis_cache

logger = logging.getLogger(__name__)


class RAGService:
    """Service for enhancing chatbot responses with document knowledge"""

    @redis_cache(ttl=3600, key_prefix="persona_context")
    async def get_persona_context(self, persona: str) -> dict:
        """Get cached persona context"""
        return self.persona_context.get(persona, {})

    def __init__(self, document_service: DocumentProcessingService, query_service: DocumentQueryService):
        """Initialize the RAG service"""
        self.document_service = document_service
        self.query_service = query_service
        self.translation_service = CrossLingualService.create_default()
        self.top_k_results = 8  # Increased for more options
        
        # CROSS-LINGUAL CONFIGURATION - DISABLED for better performance
        self.cross_lingual_enabled = False  # Disabled to eliminate 50+ second delays
        self.cross_lingual_threshold_adjustment = 0.15  # Lower threshold for translated queries
        
        # SIMILARITY THRESHOLDS - Ajustat pentru cross-lingual search
        self.similarity_threshold = 0.55  # Reduced for cross-lingual matches
        self.cross_lingual_threshold = 0.45  # Even lower for translated queries 
        self.high_confidence_threshold = 0.75   # Reduced for multilingual context
        self.medium_confidence_threshold = 0.55  # Same as base threshold
        
        # MARGIN RULE for ambiguity detection
        self.margin_threshold = 0.02  # Minimum gap between top results (lowered for educational content)
        
        # RERANKING THRESHOLDS
        self.rerank_threshold = 60  # Azure OpenAI rerank score (0-100)
        
        # CONTEXT MANAGEMENT
        self.max_context_tokens = 3000  # Token limit for context

        self.no_context_message = "Nu am suficiente informații pentru a răspunde la această întrebare. Te rog să reformulezi întrebarea sau să încerci o altă întrebare legată de subiectele educaționale pe care le cunosc."
        
        # QUERY PREPROCESSING - Educational patterns
        self.educational_patterns = {
            'ce este': 'definiție concept explicare',
            'ce sunt': 'definiție concepte explicare',
            'cum să': 'proces metodă procedură ghid',
            'cum pot': 'proces metodă procedură ghid',
            'cum functioneaza': 'functionare mecanism proces',
            'de ce': 'cauză motiv explicație',
            'pentru ce': 'scop obiectiv motivație',
            'când': 'timp perioadă moment',
            'unde': 'locație situație context loc',
            'cine': 'persoană responsabil',
            'care sunt': 'listă enumerare exemple',
            'exemple': 'exemplificare ilustrare cazuri',
            'diferența': 'comparație contrast deosebire',
            'avantaje': 'beneficii pozitive plus',
            'dezavantaje': 'negative minus probleme'
        }
        
        # PERSONA CONTEXT
        self.persona_context = {
            'elev': 'explicație simplă exemple practice exerciții',
            'profesor': 'metodologie pedagogică resurse didactice strategii predare',
            'parinte': 'ghidare sprijin acasă progres dezvoltare copil'
        }
        
        # QUERY EXPANSION - Synonyms and related terms
        self.educational_synonyms = {
            'elevi': ['studenți', 'cursanți', 'școlarați', 'copii', 'tineri'],
            'profesor': ['cadru didactic', 'învățător', 'educator', 'dascăl', 'mentor'],
            'învățare': ['educație', 'instruire', 'pregătire', 'formare', 'dezvoltare'],
            'școală': ['instituție educațională', 'unitate școlară', 'liceu', 'gimnaziu'],
            'cunoștințe': ['informații', 'noțiuni', 'concepte', 'știință', 'erudiție'],
            'metodă': ['tehnică', 'procedură', 'abordare', 'strategie', 'mod'],
            'evaluare': ['notare', 'apreciere', 'verificare', 'testare', 'măsurare'],
            'comportament': ['atitudine', 'conduită', 'ținută', 'manifestare'],
            'dezvoltare': ['creștere', 'evoluție', 'progres', 'maturizare', 'formare'],
            'comunicare': ['dialog', 'interacțiune', 'schimb', 'conversație', 'discuție']
        }
        
        # CONTEXTUAL TERMS for semantic expansion
        self.contextual_terms = {
            'climat': ['atmosferă', 'mediu', 'ambianță', 'context', 'cadru'],
            'prietenos': ['pozitiv', 'plăcut', 'primitor', 'deschis', 'călduros'],
            'relații': ['legături', 'conexiuni', 'rapoarte', 'interacțiuni'],
            'motivație': ['interes', 'dorință', 'entuziasm', 'angajament'],
            'performanță': ['rezultate', 'realizări', 'succese', 'progres']
        }
    
    async def preprocess_query(self, query: str, persona: str = 'elev') -> str:
        """Preprocessing query pentru rezultate mai bune
        
        Args:
            query: Query original
            persona: Persona utilizatorului (elev, profesor, parinte)
            
        Returns:
            Enhanced query cu context educațional
        """
        enhanced_query = query.lower()
        original_query = query
        
        logger.debug(f"🔍 RAG: Preprocessing query for persona '{persona}': '{query[:100]}{'...' if len(query) > 100 else ''}'")
        
        # Add educational context based on patterns
        for pattern, enhancement in self.educational_patterns.items():
            if pattern in enhanced_query:
                enhanced_query = f"{original_query} {enhancement}"
                logger.debug(f"🔍 RAG: Enhanced query with pattern '{pattern}' -> added '{enhancement}'")
                break  # Only first match to avoid over-enhancement
                
        # Add persona-specific context using cached version
        persona_context = await self.get_persona_context(persona)
        if persona_context:
            persona_enhancement = persona_context
            enhanced_query = f"{enhanced_query} {persona_enhancement}"
            logger.debug(f"🔍 RAG: Added persona context for '{persona}': '{persona_enhancement}'")
        
        # If query was enhanced, log the improvement
        if enhanced_query != original_query:
            logger.debug(f"🔍 RAG: Enhanced query from '{original_query[:50]}...' to include educational context")
            logger.debug(f"🔍 RAG: Enhanced query: '{enhanced_query[:100]}{'...' if len(enhanced_query) > 100 else ''}'")
        else:
            logger.debug(f"🔍 RAG: Query not enhanced - no matching patterns found for: '{query[:50]}{'...' if len(query) > 50 else ''}'")
            
        return enhanced_query if enhanced_query != original_query else original_query
    
    def expand_query_with_synonyms(self, query: str, max_expansions: int = 2) -> str:
        """Expand query cu sinonime și termeni contextuali
        
        Args:
            query: Query original
            max_expansions: Numărul maxim de expansiuni per termen
            
        Returns:
            Expanded query cu sinonime relevante
        """
        expanded_terms = []
        query_lower = query.lower()
        
        # Search for educational synonyms
        for term, synonyms in self.educational_synonyms.items():
            if term in query_lower:
                # Add best synonyms (limited by max_expansions)
                selected_synonyms = synonyms[:max_expansions]
                expanded_terms.extend(selected_synonyms)
                logger.info(f"🔍 RAG: Expanded '{term}' with synonyms: {selected_synonyms}")
        
        # Search for contextual terms
        for term, contexts in self.contextual_terms.items():
            if term in query_lower:
                # Add contextual terms (limited by max_expansions)
                selected_contexts = contexts[:max_expansions]
                expanded_terms.extend(selected_contexts)
                logger.info(f"🔍 RAG: Added contextual terms for '{term}': {selected_contexts}")
        
        if expanded_terms:
            expanded_query = f"{query} {' '.join(expanded_terms)}"
            logger.info(f"🔍 RAG: Query expansion applied: '{query}' → '{expanded_query[:100]}{'...' if len(expanded_query) > 100 else ''}'")
            return expanded_query
        else:
            logger.info(f"🔍 RAG: No synonym expansion applied for: '{query[:50]}{'...' if len(query) > 50 else ''}'")
            return query
    
    def hybrid_search(self, vector_results: list, keyword_matches: list, alpha: float = 0.7) -> list:
        """Combine vector similarity cu keyword matching pentru rezultate hibride
        
        Args:
            vector_results: Rezultate din similarity search
            keyword_matches: Rezultate din keyword matching 
            alpha: Weight pentru vector scores (1-alpha pentru keyword)
            
        Returns:
            Combined și reranked rezultate
        """
        # Create combined scoring
        combined_docs = {}
        
        # Process vector results
        for doc in vector_results:
            source = doc.get('source', 'unknown')
            doc_id = f"{source}_{hash(doc['content'])}"
            combined_docs[doc_id] = {
                'content': doc['content'],
                'source': source,
                'vector_score': doc['score'],
                'keyword_score': 0.0,  # Default
                'doc_obj': doc
            }
        
        # Process keyword matches and boost scores
        for match in keyword_matches:
            source = match.get('source', 'unknown')
            doc_id = f"{source}_{hash(match['content'])}"
            if doc_id in combined_docs:
                # Document found in both - boost it
                combined_docs[doc_id]['keyword_score'] = match.get('keyword_score', 0.8)
            else:
                # Keyword-only match
                combined_docs[doc_id] = {
                    'content': match['content'],
                    'source': source,
                    'vector_score': 0.3,  # Lower base score for keyword-only
                    'keyword_score': match.get('keyword_score', 0.8),
                    'doc_obj': match
                }
        
        # Calculate hybrid scores
        hybrid_results = []
        for doc_data in combined_docs.values():
            hybrid_score = (
                alpha * doc_data['vector_score'] + 
                (1 - alpha) * doc_data['keyword_score']
            )
            
            # Create result doc with hybrid score
            hybrid_doc = doc_data['doc_obj'].copy()
            hybrid_doc['score'] = hybrid_score
            hybrid_doc['vector_score'] = doc_data['vector_score']
            hybrid_doc['keyword_score'] = doc_data['keyword_score']
            
            hybrid_results.append(hybrid_doc)
        
        # Sort by hybrid score descending
        hybrid_results.sort(key=lambda x: x['score'], reverse=True)
        
        logger.info(f"🔍 RAG: Hybrid search combined {len(vector_results)} vector + {len(keyword_matches)} keyword results → {len(hybrid_results)} total")
        
        return hybrid_results
    
    def extract_keywords(self, query: str, min_length: int = 3) -> list:
        """Extract keywords din query pentru keyword matching
        
        Args:
            query: Query original
            min_length: Lungimea minimă a keyword-urilor
            
        Returns:
            Lista de keywords relevante
        """
        import re
        
        # Remove punctuation and split
        words = re.findall(r'\b\w+\b', query.lower())
        
        # Filter stopwords (basic Romanian stopwords)
        stopwords = {
            'și', 'sau', 'dar', 'că', 'de', 'la', 'în', 'cu', 'pe', 'pentru', 
            'din', 'prin', 'către', 'despre', 'după', 'înainte', 'între',
            'acest', 'această', 'acestea', 'aceste', 'un', 'una', 'unei',
            'ce', 'cum', 'când', 'unde', 'cine', 'care', 'al', 'a', 'ai', 'ale'
        }
        
        keywords = [
            word for word in words 
            if len(word) >= min_length and word not in stopwords
        ]
        
        logger.info(f"🔍 RAG: Extracted {len(keywords)} keywords from query: {keywords}")
        return keywords
    
    async def advanced_query_processing(self, query: str, persona: str = 'elev', use_hybrid: bool = False) -> Dict[str, Any]:
        """Advanced query processing cu suport cross-lingual pentru română ⟷ engleză
        
        Args:
            query: Query original 
            persona: Persona utilizatorului 
            use_hybrid: Activează hybrid search (implicit False)
            
        Returns:
            Dictionary cu rezultate procesate și metadate
        """
        logger.debug(f"🎆 RAG: Starting cross-lingual query processing for: '{query[:50]}{'...' if len(query) > 50 else ''}'")        
        
        # STEP 1: Cross-lingual query generation dacă e activat
        if self.cross_lingual_enabled:
            return await self._cross_lingual_query_processing(query, persona, use_hybrid)
        
        # STEP 2: Fallback la procesare standard
        clean_query = query.strip()
        logger.info(f"🚀 RAG: Using original query without enhancement: '{clean_query}'")
        
        # STEP 3: Vector Similarity Search using DocumentQueryService
        vector_results = self.query_service.search_documents(clean_query, k=self.top_k_results)
        logger.info(f"🚀 RAG: Vector search returned {len(vector_results)} results with top_k={self.top_k_results}")
        
        if not use_hybrid:
            # Return vector results only - cleaner and more precise
            return {
                'results': vector_results,
                'method': 'vector_only',
                'original_query': query,
                'processed_query': clean_query
            }
        
        # STEP 3: Optional Hybrid Search (disabled by default)
        keywords = self.extract_keywords(query)
        
        # Simulate Keyword Matching
        keyword_results = []
        if keywords:
            for doc in vector_results:
                content_lower = doc['content'].lower()
                keyword_score = 0.0
                
                for keyword in keywords:
                    if keyword in content_lower:
                        tf = content_lower.count(keyword) / len(content_lower.split())
                        keyword_score += tf * 0.5
                
                if keyword_score > 0:
                    doc_copy = doc.copy()
                    doc_copy['keyword_score'] = min(keyword_score, 1.0)
                    keyword_results.append(doc_copy)
        
        logger.info(f"🚀 RAG: Keyword matching found {len(keyword_results)} results")
        
        if keyword_results:
            hybrid_results = self.hybrid_search(vector_results, keyword_results, alpha=0.7)
        else:
            hybrid_results = vector_results
            logger.info(f"🚀 RAG: No keyword matches found, using vector results only")
        
        logger.info(f"🚀 RAG: Advanced processing complete: {len(hybrid_results)} final results")
        
        return {
            'results': hybrid_results,
            'method': 'hybrid' if keyword_results else 'vector_fallback',
            'original_query': query,
            'processed_query': clean_query,
            'keywords': keywords,
            'vector_count': len(vector_results),
            'keyword_count': len(keyword_results)
        }
    
    async def _cross_lingual_query_processing(self, query: str, persona: str = 'elev', use_hybrid: bool = False) -> Dict[str, Any]:
        """Cross-lingual query processing pentru română ⟷ engleză"""
        logger.debug(f"🌐 RAG: Starting cross-lingual processing for: '{query[:50]}{'...' if len(query) > 50 else ''}'") 
        
        # Generate multiple query variants pentru cross-lingual search
        cross_lingual_queries = await self.translation_service.create_query_variants(query, persona)
        
        all_results = []
        query_results = {}
        
        # Execute search pentru fiecare query variant
        for i, query_variant in enumerate(cross_lingual_queries):
            variant_query = query_variant.query
            logger.debug(f"🌐 RAG: Executing search {i+1}/{len(cross_lingual_queries)}: '{variant_query[:40]}...' [{query_variant.variant_type}]")
            
            try:
                # Execute vector search
                variant_results = self.query_service.search_documents(variant_query, k=self.top_k_results)
                
                # Adjust scores based on query type and cross-lingual factors
                adjusted_results = []
                for doc in variant_results:
                    # Calculate cross-lingual adjusted score
                    adjusted_score = self.translation_service.calculate_adjusted_score(
                        doc['score'], query_variant
                    )
                    
                    # Create adjusted document
                    adjusted_doc = doc.copy()
                    adjusted_doc['score'] = adjusted_score
                    adjusted_doc['original_score'] = doc['score']
                    adjusted_doc['query_variant'] = query_variant.variant_type
                    adjusted_doc['query_language'] = query_variant.language.value if hasattr(query_variant.language, 'value') else str(query_variant.language)
                    adjusted_doc['query_weight'] = query_variant.weight
                    
                    adjusted_results.append(adjusted_doc)
                
                query_results[variant_query] = adjusted_results
                all_results.extend(adjusted_results)
                
                logger.debug(f"🌐 RAG: Query variant '{query_variant.variant_type}' returned {len(variant_results)} results (adjusted to {len(adjusted_results)})")
                
            except Exception as e:
                logger.warning(f"🌐 RAG: Query variant failed: {variant_query[:30]}... - {e}")
                continue
        
        if not all_results:
            logger.warning(f"🌐 RAG: No results from any cross-lingual query variants")
            return {
                'results': [],
                'method': 'cross_lingual_no_results',
                'original_query': query,
                'cross_lingual_queries': len(cross_lingual_queries),
                'query_variants': query_results
            }
        
        # Deduplicate și merge rezultate based on content similarity
        final_results = self._deduplicate_cross_lingual_results(all_results)
        
        # Sort by adjusted score
        final_results.sort(key=lambda x: x['score'], reverse=True)
        
        # Limit la top k
        final_results = final_results[:self.top_k_results]
        
        logger.debug(f"🌐 RAG: Cross-lingual processing complete: {len(all_results)} → {len(final_results)} final results")
        
        return {
            'results': final_results,
            'method': 'cross_lingual',
            'original_query': query,
            'cross_lingual_queries': len(cross_lingual_queries),
            'total_raw_results': len(all_results),
            'query_variants': {k: len(v) for k, v in query_results.items()}
        }
    
    def _deduplicate_cross_lingual_results(self, results: list) -> list:
        """Deduplicate results bazat pe similaritatea conținutului"""
        if not results:
            return results
        
        # Group by source and content hash pentru deduplicare
        unique_results = {}
        
        for result in results:
            # Create unique key based on source and content hash
            source = result.get('source', 'unknown')
            content_hash = hash(result.get('content', ''))
            unique_key = f"{source}_{content_hash}"
            
            # Keep result with highest score
            if unique_key not in unique_results or result['score'] > unique_results[unique_key]['score']:
                unique_results[unique_key] = result
        
        deduplicated = list(unique_results.values())
        
        logger.debug(f"🔄 RAG: Deduplicated {len(results)} → {len(deduplicated)} unique results")
        return deduplicated
    
    def apply_margin_rule(self, documents: list) -> list:
        """Apply margin rule to detect ambiguous results where top documents have similar scores.
        
        Args:
            documents: List of documents sorted by score (descending)
            
        Returns:
            Filtered documents that pass margin rule
        """
        if len(documents) < 2:
            return documents
        
        top_score = documents[0]['score']
        second_score = documents[1]['score']
        
        # Check if we have cross-lingual results for adaptive threshold
        has_cross_lingual = any(doc.get('query_variant') for doc in documents)
        active_threshold = self.cross_lingual_threshold if has_cross_lingual else self.similarity_threshold
        
        # If top result is below threshold, reject all
        if top_score < active_threshold:
            threshold_label = "cross-lingual" if has_cross_lingual else "standard"
            logger.info(f"🎯 RAG: Top score {top_score:.3f} below {threshold_label} threshold {active_threshold}")
            return []
        
        # Apply margin rule: if top two results are too close, it indicates ambiguity
        margin = top_score - second_score
        if margin < self.margin_threshold:
            logger.warning(f"🎯 RAG: Small margin detected: {margin:.3f} (required: {self.margin_threshold})")
            logger.info(f"🎯 RAG: Top scores: {top_score:.3f}, {second_score:.3f}")
            
            # NEW LOGIC: For hybrid results, check original vector scores for true quality assessment
            # Hybrid scores can be diluted, but original vector scores show true document relevance
            top_vector_score = documents[0].get('vector_score', top_score)
            
            if top_vector_score >= 0.85:  # High original vector score indicates strong relevance
                logger.info(f"🎯 RAG: High original vector score ({top_vector_score:.3f}) with small hybrid margin - accepting")
                return documents
            elif top_score >= self.high_confidence_threshold:
                logger.info(f"🎯 RAG: High hybrid score with small margin - accepting (indicates multiple good documents)")
                return documents
            
            # For medium scores + small margin, be more selective
            high_confidence_docs = [doc for doc in documents if doc['score'] >= self.high_confidence_threshold]
            if not high_confidence_docs:
                logger.info(f"🎯 RAG: Medium scores + small margin = true ambiguity, rejecting")
                return []
            return high_confidence_docs
        
        logger.info(f"🎯 RAG: Clear margin detected: {margin:.3f} - accepting normal filtering")
        return documents
    
    def apply_advanced_filtering(self, query: str, documents: list) -> list:
        """Apply comprehensive filtering rules to prevent false positives.
        
        Args:
            query: User's question
            documents: Retrieved documents
            
        Returns:
            Filtered documents that pass all criteria
        """
        if not documents:
            return documents
        
        logger.info(f"🔍 RAG: Applying advanced filtering to {len(documents)} documents")
        
        # Sort by score descending for margin rule
        sorted_docs = sorted(documents, key=lambda x: x['score'], reverse=True)
        
        # Step 1: Apply margin rule
        margin_filtered = self.apply_margin_rule(sorted_docs)
        logger.info(f"🔍 RAG: Margin rule: {len(margin_filtered)}/{len(documents)} documents passed")
        
        if not margin_filtered:
            return []
        
        # Step 2: Apply adaptive similarity threshold (lower for cross-lingual)
        # Check if we have cross-lingual results (with query_variant metadata)
        has_cross_lingual = any(doc.get('query_variant') for doc in margin_filtered)
        active_threshold = self.cross_lingual_threshold if has_cross_lingual else self.similarity_threshold
        
        threshold_filtered = [doc for doc in margin_filtered if doc['score'] >= active_threshold]
        threshold_label = "cross-lingual" if has_cross_lingual else "standard"
        logger.info(f"🔍 RAG: {threshold_label} threshold filter ({active_threshold}): {len(threshold_filtered)}/{len(margin_filtered)} documents passed")
        
        if not threshold_filtered:
            # Log detailed info about why documents were rejected
            max_score = max(doc['score'] for doc in margin_filtered) if margin_filtered else 0
            logger.warning(f"🔍 RAG: ⚠️ All documents below threshold! Max score: {max_score:.3f} vs required {self.similarity_threshold}")
            return []
        
        # Step 3: Apply quality-based filtering for all queries
        # If we have multiple documents, prefer higher quality ones
        if len(threshold_filtered) > 1:
            # Check if we have high-quality results
            high_quality_docs = [doc for doc in threshold_filtered if doc['score'] >= self.high_confidence_threshold]
            
            if len(high_quality_docs) >= 1:
                # If we have high-quality results, prefer them over medium-quality ones
                logger.info(f"🔍 RAG: Found {len(high_quality_docs)} high-quality documents, using them instead of all {len(threshold_filtered)}")
                return high_quality_docs
        
        return threshold_filtered
    
    def intelligent_context_truncation(self, filtered_docs: list, max_tokens: int = 3000) -> str:
        """Intelligent truncation care păstrează cele mai relevante informații
        
        Args:
            filtered_docs: Lista documentelor filtrate cu scores
            max_tokens: Numărul maxim de tokens pentru context
            
        Returns:
            Context inteligent trunchiat
        """
        # Sort by score descending pentru cele mai relevante informații
        sorted_docs = sorted(filtered_docs, key=lambda x: x['score'], reverse=True)
        
        context_parts = []
        estimated_tokens = 0
        truncated_count = 0
        
        for doc in sorted_docs:
            content = doc['content']
            source = doc.get('source', 'unknown')
            
            # Rough token estimation (4 chars = 1 token for Romanian)
            doc_header = f"Document: {source}\nContent: "
            content_tokens = len(content) // 4
            header_tokens = len(doc_header) // 4
            total_doc_tokens = content_tokens + header_tokens
            
            if estimated_tokens + total_doc_tokens > max_tokens:
                # Calculate remaining space
                remaining_tokens = max_tokens - estimated_tokens - header_tokens
                
                if remaining_tokens > 100:  # Only if meaningful space left
                    truncated_content = content[:remaining_tokens * 4] + "..."
                    context_parts.append(f"{doc_header}{truncated_content}")
                    truncated_count += 1
                    logger.info("📏 RAG: Truncated document chunk to fit token limit")
                
                # Stop processing more documents
                break
                
            context_parts.append(f"{doc_header}{content}")
            estimated_tokens += total_doc_tokens
            
        final_context = "\n\n".join(context_parts)
        logger.info(f"📏 RAG: Context built with {len(context_parts)} chunks (~{estimated_tokens} tokens), {truncated_count} truncated")
        
        return final_context

    async def enhance_prompt_with_context(self, query: str, persona: str = 'elev', recent_chat: list = None, last_citations: list = None) -> Dict[str, Any]:
        """
        Enhance the prompt with relevant context from the vector store

        Args:
            query: The user's question
            persona: The user persona (elev, profesor, parinte)
            recent_chat: Recent chat messages for context (optional)
            last_citations: Recent document citations (optional)

        Returns:
            Dictionary with enhanced system prompt and context used
        """
        logger.info(f"🤖 RAG: Starting context enhancement for query: '{query[:100]}{'...' if len(query) > 100 else ''}'")
        
        return await self._try_context_enhancement(query, persona, recent_chat, last_citations, is_retry=False)
    
    async def _try_context_enhancement(self, query: str, persona: str, recent_chat: list, last_citations: list, is_retry: bool = False) -> Dict[str, Any]:
        """
        Internal method to try context enhancement with optional retry logic
        """
        retry_prefix = "🔄 RAG (RETRY)" if is_retry else "🤖 RAG"
        
        try:
            # ADVANCED QUERY PROCESSING - Phase 2 features
            processed_query = await self.advanced_query_processing(query, persona)
            
            relevant_docs = processed_query['results']
            logger.debug(f"{retry_prefix}: Found {len(relevant_docs)} documents from similarity search")

            # ENHANCED LOGGING for debugging
            if relevant_docs:
                scores = [doc["score"] for doc in relevant_docs]
                logger.debug(f"{retry_prefix}: Score distribution: max={max(scores):.3f}, min={min(scores):.3f}, avg={sum(scores)/len(scores):.3f}")
                
                # Log confidence tiers
                high_conf = [doc for doc in relevant_docs if doc["score"] >= self.high_confidence_threshold]
                medium_conf = [doc for doc in relevant_docs if doc["score"] >= self.medium_confidence_threshold]
                logger.debug(f"{retry_prefix}: Confidence tiers - High: {len(high_conf)}, Medium: {len(medium_conf)}, Total: {len(relevant_docs)}")
            
            # APPLY ADVANCED FILTERING to prevent false positives
            filtered_docs = self.apply_advanced_filtering(query, relevant_docs)
            logger.info(f"{retry_prefix}: Advanced filtering result: {len(filtered_docs)} documents passed all criteria")

            # If no documents found and this is the first attempt, try with query enhancement
            if not filtered_docs and not is_retry:
                return await self._retry_with_enhanced_query(query, persona, recent_chat, last_citations)
            
            # Also retry for detected follow-up queries (regardless of scores)
            if not is_retry and filtered_docs:
                from app.infrastructure.search.query_rewriter import is_followup
                if is_followup(query):
                    logger.info(f"{retry_prefix}: Detected follow-up query '{query}', trying enhancement")
                    enhanced_result = await self._retry_with_enhanced_query(query, persona, recent_chat, last_citations)
                    # Only use enhanced result if it found results (even if scores are similar)
                    if enhanced_result["has_context"]:
                        enhanced_sources = len(enhanced_result.get("sources", []))
                        original_sources = len(filtered_docs)
                        logger.info(f"{retry_prefix}: Enhanced query found {enhanced_sources} sources vs {original_sources} original")
                        return enhanced_result
                    # Otherwise continue with original results
                    logger.info(f"{retry_prefix}: Enhancement didn't improve results, using original")
            
            # Fallback: Also retry for very short queries with low-quality results
            elif not is_retry and len(query.strip()) <= 15 and filtered_docs:
                max_score = max(doc['score'] for doc in filtered_docs) if filtered_docs else 0
                if max_score < 0.75:  # Lower threshold for very short queries
                    logger.info(f"{retry_prefix}: Very short query '{query}' with low max score {max_score:.3f}, trying enhancement")
                    enhanced_result = await self._retry_with_enhanced_query(query, persona, recent_chat, last_citations)
                    if enhanced_result["has_context"]:
                        return enhanced_result
            
            if not filtered_docs:
                logger.info(f"{retry_prefix}: No documents passed filtering - returning no-context response")
                return {
                    "has_context": False,
                    "context": "",
                    "sources": [],
                    "no_context_message": self.no_context_message,
                    "enhanced_attempted": is_retry
                }

            sources = []
            seen_sources = set()
            for doc in filtered_docs:
                source_name = doc.get("source", "unknown")
                if source_name not in seen_sources:
                    sources.append({
                        "filename": source_name,
                        "content": doc["content"],
                        "score": doc["score"]
                    })
                    seen_sources.add(source_name)
                    
            logger.info(f"{retry_prefix}: Successfully enhanced context with {len(filtered_docs)} chunks from {len(sources)} unique sources")

            # INTELLIGENT CONTEXT TRUNCATION
            context = self.intelligent_context_truncation(filtered_docs, self.max_context_tokens)

            return {
                "has_context": True,
                "context": context,
                "sources": sources,
                "no_context_message": None,
                "enhanced_attempted": is_retry
            }

        except Exception as e:
            logger.error(f"❌ {retry_prefix}: Error enhancing prompt with context: {str(e)}")
            return {
                "has_context": False,
                "context": "",
                "sources": [],
                "no_context_message": self.no_context_message,
                "enhanced_attempted": is_retry
            }
    
    async def _retry_with_enhanced_query(self, original_query: str, persona: str, recent_chat: list, last_citations: list) -> Dict[str, Any]:
        """
        Retry search with an enhanced/rewritten query when no context found
        """
        # Only retry if we have query rewriter enabled and sufficient context
        if not settings.QUERY_REWRITE_ENABLED:
            logger.info("🔄 RAG: Query rewrite disabled, skipping retry")
            return {
                "has_context": False,
                "context": "",
                "sources": [],
                "no_context_message": self.no_context_message,
                "enhanced_attempted": False
            }
        
        # Check if we have context for enhancement (chat history or citations)
        if not recent_chat and not last_citations:
            logger.info("🔄 RAG: No chat context available for query enhancement")
            return {
                "has_context": False,
                "context": "",
                "sources": [],
                "no_context_message": self.no_context_message,
                "enhanced_attempted": False
            }
        
        try:
            # Try to enhance the query
            from app.infrastructure.search.query_rewriter import QueryRewriter
            rewriter = QueryRewriter()
            enhanced_query = rewriter.rewrite(original_query, recent_chat or [], last_citations or [], persona)
            
            # Only proceed if enhancement actually changed the query
            if not enhanced_query or enhanced_query == original_query:
                logger.info("🔄 RAG: Query enhancement didn't produce a different query")
                return {
                    "has_context": False,
                    "context": "",
                    "sources": [],
                    "no_context_message": self.no_context_message,
                    "enhanced_attempted": False
                }
            
            logger.info(f"🔄 RAG: Retrying with enhanced query: '{original_query}' → '{enhanced_query}'")
            
            # Retry the search with enhanced query
            return await self._try_context_enhancement(enhanced_query, persona, recent_chat, last_citations, is_retry=True)
            
        except Exception as e:
            logger.warning(f"🔄 RAG: Query enhancement failed: {e}")
            return {
                "has_context": False,
                "context": "",
                "sources": [],
                "no_context_message": self.no_context_message,
                "enhanced_attempted": False
            }

    def format_enhanced_prompt(self, original_system_prompt: str, context_data: Dict[str, Any]) -> str:
        """
        Format the enhanced system prompt with retrieved context

        Args:
            original_system_prompt: The original system prompt
            context_data: Context data from enhance_prompt_with_context

        Returns:
            Enhanced system prompt
        """
        if not context_data["has_context"]:
            return original_system_prompt

        enhanced_prompt = f"{original_system_prompt}\n\n" \
                          f"INSTRUCȚIUNI STRICTE: Folosește EXCLUSIV sursele de mai jos. Dacă nu există informație relevantă, " \
                          f"spune explicit «Nu am informații relevante» — nu specula și nu extinde informații dincolo de ele. " \
                          f"NU folosi cunoștințele tale generale. Dacă întrebarea nu poate fi răspunsă cu informațiile furnizate, " \
                          f"refuză să răspunzi și explică că nu ai suficiente informații în sursele disponibile.\n\n" \
                          f"SURSE DOCUMENTARE:\n{context_data['context']}\n\n" \
                          f"Citează sursa pentru fiecare afirmație în mod natural (ex: 'Conform [document],...'). " \
                          f"Răspunde doar pe baza informațiilor de mai sus - nu adăuga nimic din exterior."

        return enhanced_prompt

            
