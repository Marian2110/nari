import logging
from typing import Dict, Any, Optional

import redis

from app.application.services.document_query_service import DocumentQueryService

logger = logging.getLogger(__name__)


class RAGServiceV2:
    def __init__(self, query_service: DocumentQueryService, redis_client: Optional[redis.Redis] = None):
        """Initialize the RAG service V2"""
        self.query_service = query_service
        self.redis_client = redis_client
        self.top_k_results = 8

        # SIMILARITY THRESHOLDS - Simplified (no cross-lingual)
        self.similarity_threshold = 0.55
        self.high_confidence_threshold = 0.75
        self.medium_confidence_threshold = 0.55

        # MARGIN RULE for ambiguity detection
        self.margin_threshold = 0.02

        # CONTEXT MANAGEMENT
        self.max_context_tokens = 3000

        self.no_context_message = ("Nu am suficiente informații pentru a răspunde la această întrebare. "
                                   "Te rog să reformulezi întrebarea sau să încerci o altă întrebare legată "
                                   "de subiectele educaționale pe care le cunosc.")

        # QUERY PREPROCESSING - Educational patterns (preserved from V1)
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

        # PERSONA CONTEXT (preserved from V1)
        self.persona_context = {
            'elev': 'explicație simplă exemple practice exerciții',
            'profesor': 'metodologie pedagogică resurse didactice strategii predare',
            'parinte': 'ghidare sprijin acasă progres dezvoltare copil'
        }

        # QUERY EXPANSION - Synonyms (preserved from V1)
        self.educational_synonyms = {
            'elevi': ['studenți', 'cursanți', 'școlari', 'copii', 'tineri'],
            'profesor': ['cadru didactic', 'învățător', 'educator', 'dascăl', 'mentor'],
            'învățare': ['educație', 'instruire', 'pregătire', 'formare', 'dezvoltare'],
            'școală': ['instituție educațională', 'unitate școlară', 'liceu', 'gimnaziu'],
            'cunoștințe': ['informații', 'noțiuni', 'concepte', 'știință'],
            'metodă': ['tehnică', 'procedură', 'abordare', 'strategie', 'mod'],
            'evaluare': ['notare', 'apreciere', 'verificare', 'testare', 'măsurare'],
            'comportament': ['atitudine', 'conduită', 'ținută', 'manifestare'],
            'dezvoltare': ['creștere', 'evoluție', 'progres', 'maturizare', 'formare'],
            'comunicare': ['dialog', 'interacțiune', 'schimb', 'conversație', 'discuție']
        }

    async def get_persona_context(self, persona: str) -> str:
        """Get cached persona context with Redis support"""
        cache_key = f"persona_context_v2:{persona}"

        # Try to get from Redis cache first
        if self.redis_client:
            try:
                cached_value = self.redis_client.get(cache_key)
                if cached_value:
                    logger.debug(f"✅ Cache hit for persona '{persona}'")
                    return cached_value
            except Exception as e:
                logger.warning(f"Redis cache error for persona '{persona}': {e}")

        # Get from memory and cache it
        context = self.persona_context.get(persona, '')

        # Store in Redis for future use
        if self.redis_client and context:
            try:
                self.redis_client.setex(cache_key, 3600, context)  # 1 hour TTL
                logger.debug(f"✅ Cached persona context for '{persona}'")
            except Exception as e:
                logger.warning(f"Failed to cache persona context: {e}")

        return context

    async def preprocess_query(self, query: str, persona: str = 'elev') -> str:
        """
        Preprocessing query
        
        Args:
            query: Query original
            persona: Persona utilizatorului (elev, profesor, parinte)
            
        Returns:
            Enhanced query cu context educațional
        """
        enhanced_query = query.lower()
        original_query = query

        logger.debug(f"V2 RAG: Preprocessing query for persona '{persona}': '{query[:100]}...'")

        # Add educational context based on patterns
        for pattern, enhancement in self.educational_patterns.items():
            if pattern in enhanced_query:
                enhanced_query = f"{original_query} {enhancement}"
                logger.debug(f"V2 RAG: Enhanced query with pattern '{pattern}' -> added '{enhancement}'")
                break  # Only first match to avoid over-enhancement

        # Add persona-specific context using cached version
        persona_context = await self.get_persona_context(persona)
        if persona_context:
            enhanced_query = f"{enhanced_query} {persona_context}"
            logger.debug(f"V2 RAG: Added persona context for '{persona}': '{persona_context}'")

        # If query was enhanced, log the improvement
        if enhanced_query != original_query:
            logger.debug(f"V2 RAG: Enhanced query from '{original_query[:50]}...' to include educational context")
        else:
            logger.debug("V2 RAG: Query not enhanced - no matching patterns found")

        return enhanced_query if enhanced_query != original_query else original_query

    def expand_query_with_synonyms(self, query: str, max_expansions: int = 2) -> str:
        """
        Expand query cu sinonime și termeni contextuali
        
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
                logger.info(f"V2 RAG: Expanded '{term}' with synonyms: {selected_synonyms}")

        if expanded_terms:
            expanded_query = f"{query} {' '.join(expanded_terms)}"
            logger.info(f"V2 RAG: Query expansion applied: '{query}' → '{expanded_query[:100]}...'")
            return expanded_query
        else:
            logger.info("V2 RAG: No synonym expansion applied")
            return query

    @staticmethod
    def extract_keywords(query: str, min_length: int = 3) -> list:
        """
        Extract keywords din query pentru keyword matching
        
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

        logger.debug(f"V2 RAG: Extracted {len(keywords)} keywords from query: {keywords}")
        return keywords

    def hybrid_search(self, vector_results: list, keyword_matches: list, alpha: float = 0.7) -> list:
        """
        Combine vector similarity cu keyword matching pentru rezultate hibride
        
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

        logger.debug(
            f"V2 RAG: Hybrid search combined {len(vector_results)} vector + {len(keyword_matches)} keyword results → {len(hybrid_results)} total")

        return hybrid_results

    def apply_margin_rule(self, documents: list) -> list:
        """
        Apply margin rule to detect ambiguous results (preserved from V1, simplified)
        
        Args:
            documents: List of documents sorted by score (descending)
            
        Returns:
            Filtered documents that pass margin rule
        """
        if len(documents) < 2:
            return documents

        top_score = documents[0]['score']
        second_score = documents[1]['score']

        # If top result is below threshold, reject all
        if top_score < self.similarity_threshold:
            logger.debug(f"V2 RAG: Top score {top_score:.3f} below threshold {self.similarity_threshold}")
            return []

        # Apply margin rule: if top two results are too close, it indicates ambiguity
        margin = top_score - second_score
        if margin < self.margin_threshold:
            logger.warning(f"V2 RAG: Small margin detected: {margin:.3f} (required: {self.margin_threshold})")
            logger.debug(f"V2 RAG: Top scores: {top_score:.3f}, {second_score:.3f}")

            # Check for high quality results
            top_vector_score = documents[0].get('vector_score', top_score)

            if top_vector_score >= 0.85:
                logger.debug(
                    f"V2 RAG: High original vector score ({top_vector_score:.3f}) with small margin - accepting")
                return documents
            elif top_score >= self.high_confidence_threshold:
                logger.debug(
                    "V2 RAG: High hybrid score with small margin - accepting (indicates multiple good documents)")
                return documents

            # For medium scores + small margin, be more selective
            high_confidence_docs = [doc for doc in documents if doc['score'] >= self.high_confidence_threshold]
            if not high_confidence_docs:
                logger.debug("V2 RAG: Medium scores + small margin = true ambiguity, rejecting")
                return []
            return high_confidence_docs

        logger.debug(f"V2 RAG: Clear margin detected: {margin:.3f} - accepting normal filtering")
        return documents

    def apply_advanced_filtering(self, documents: list) -> list:
        """
        Apply comprehensive filtering rules (preserved from V1, simplified)
        
        Args:
            documents: Retrieved documents
            
        Returns:
            Filtered documents that pass all criteria
        """
        if not documents:
            return documents

        logger.debug(f"V2 RAG: Applying advanced filtering to {len(documents)} documents")

        # Sort by score descending for margin rule
        sorted_docs = sorted(documents, key=lambda x: x['score'], reverse=True)

        # Step 1: Apply margin rule
        margin_filtered = self.apply_margin_rule(sorted_docs)
        logger.debug(f"V2 RAG: Margin rule: {len(margin_filtered)}/{len(documents)} documents passed")

        if not margin_filtered:
            return []

        # Step 2: Apply similarity threshold
        threshold_filtered = [doc for doc in margin_filtered if doc['score'] >= self.similarity_threshold]
        logger.debug(
            f"V2 RAG: Threshold filter ({self.similarity_threshold}): {len(threshold_filtered)}/{len(margin_filtered)} documents passed")

        if not threshold_filtered:
            # Log detailed info about why documents were rejected
            max_score = max(doc['score'] for doc in margin_filtered) if margin_filtered else 0
            logger.warning(
                f"V2 RAG: All documents below threshold! Max score: {max_score:.3f} vs required {self.similarity_threshold}")
            return []

        # Step 3: Quality-based filtering
        if len(threshold_filtered) > 1:
            # Check if we have high-quality results
            high_quality_docs = [doc for doc in threshold_filtered if doc['score'] >= self.high_confidence_threshold]

            if len(high_quality_docs) >= 1:
                logger.debug(
                    f"V2 RAG: Found {len(high_quality_docs)} high-quality documents, using them instead of all {len(threshold_filtered)}")
                return high_quality_docs

        return threshold_filtered

    @staticmethod
    def intelligent_context_truncation(filtered_docs: list, max_tokens: int = 3000) -> str:
        """
        Intelligent context building with complete documents only (V2 - no truncation)

        Args:
            filtered_docs: Lista documentelor filtrate cu scores
            max_tokens: Numărul maxim de tokens pentru context

        Returns:
            Context cu documente complete (nu tăiate)
        """
        # Sort by score descending pentru cele mai relevante informații
        sorted_docs = sorted(filtered_docs, key=lambda x: x['score'], reverse=True)

        context_parts = []
        estimated_tokens = 0
        skipped_count = 0

        for doc in sorted_docs:
            content = doc['content']
            source = doc.get('source', 'unknown')

            # Rough token estimation (4 chars = 1 token for Romanian)
            doc_header = f"Document: {source}\nContent: "
            content_tokens = len(content) // 4
            header_tokens = len(doc_header) // 4
            total_doc_tokens = content_tokens + header_tokens

            # Check if this COMPLETE document fits within token limit
            if estimated_tokens + total_doc_tokens > max_tokens:
                # Document doesn't fit completely - skip it entirely
                logger.debug(
                    f"V2 RAG: Skipping document '{source}' - would exceed token limit ({total_doc_tokens} tokens)")
                skipped_count += 1
                continue  # Skip this document, try next one

            # Document fits completely - include it
            context_parts.append(f"{doc_header}{content}")
            estimated_tokens += total_doc_tokens
            logger.debug(f"V2 RAG: Included complete document '{source}' ({total_doc_tokens} tokens)")

        final_context = "\n\n".join(context_parts)
        logger.debug(
            f"V2 RAG: Context built with {len(context_parts)} complete documents (~{estimated_tokens} tokens), {skipped_count} documents skipped")

        return final_context

    async def simple_query_processing(self, query: str, persona: str = 'elev', use_hybrid: bool = True) -> Dict[
        str, Any]:
        """
        Simplified query processing (removes cross-lingual complexity)
        
        Args:
            query: Query original 
            persona: Persona utilizatorului 
            use_hybrid: Activează hybrid search
            
        Returns:
            Dictionary cu rezultate procesate și metadate
        """
        logger.debug(f"V2 RAG: Starting simplified query processing for: '{query[:50]}...'")

        # Step 1: Preprocess query with educational patterns
        logger.debug(f"V2 RAG: Original query: '{query}'")
        enhanced_query = await self.preprocess_query(query, persona)
        logger.debug(f"V2 RAG: Enhanced query: '{enhanced_query}'")

        # Step 2: Expand with synonyms
        expanded_query = self.expand_query_with_synonyms(enhanced_query)
        logger.debug(f"V2 RAG: Expanded query: '{expanded_query}'")

        # Step 3: Vector search
        vector_results = self.query_service.search_documents(expanded_query, k=self.top_k_results)
        logger.debug(f"V2 RAG: Vector search returned {len(vector_results)} results")

        # Debug: Log top vector scores
        if vector_results:
            top_scores = [doc['score'] for doc in vector_results[:3]]
            logger.debug(f"V2 RAG: Top 3 vector scores: {top_scores}")

        if not use_hybrid:
            return {
                'results': vector_results,
                'method': 'vector_only',
                'original_query': query,
                'processed_query': expanded_query
            }

        # Use pure vector search results (no keyword matching)
        logger.debug("V2 RAG: Using pure vector search results (keyword matching disabled)")
        hybrid_results = vector_results

        logger.debug(f"V2 RAG: Simplified processing complete: {len(hybrid_results)} final results")

        return {
            'results': hybrid_results,
            'method': 'vector_only',
            'original_query': query,
            'processed_query': expanded_query,
            'vector_count': len(vector_results)
        }

    async def enhance_prompt_with_context(self, query: str, persona: str) -> Dict[str, Any]:
        """
        Simplified context enhancement (removes cross-lingual and query rewriting)
        
        Args:
            query: User's question
            persona: User persona (elev, profesor, parinte)

        Returns:
            Dictionary with enhanced system prompt and context used
        """
        logger.debug(f"V2 RAG: Starting simplified context enhancement for query: '{query[:100]}...'")

        try:
            # Simplified query processing (no cross-lingual complexity)
            processed_query = await self.simple_query_processing(query, persona, use_hybrid=True)

            relevant_docs = processed_query['results']
            logger.debug(f"V2 RAG: Found {len(relevant_docs)} documents from similarity search")

            # Log score distribution for debugging
            if relevant_docs:
                scores = [doc["score"] for doc in relevant_docs]
                logger.debug(
                    f"V2 RAG: Score distribution: max={max(scores):.3f}, min={min(scores):.3f}, avg={sum(scores) / len(scores):.3f}")

                # Log confidence tiers
                high_conf = [doc for doc in relevant_docs if doc["score"] >= self.high_confidence_threshold]
                medium_conf = [doc for doc in relevant_docs if doc["score"] >= self.medium_confidence_threshold]
                logger.debug(
                    f"V2 RAG: Confidence tiers - High: {len(high_conf)}, Medium: {len(medium_conf)}, Total: {len(relevant_docs)}")

            # Apply advanced filtering
            filtered_docs = self.apply_advanced_filtering(relevant_docs)
            logger.info(f"V2 RAG: Advanced filtering result: {len(filtered_docs)} documents passed all criteria")

            if not filtered_docs:
                logger.debug("V2 RAG: No documents passed filtering - returning no-context response")
                return {
                    "has_context": False,
                    "context": "",
                    "sources": [],
                    "no_context_message": self.no_context_message
                }

            # Prepare sources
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

            logger.info(
                f"V2 RAG: Successfully enhanced context with {len(filtered_docs)} chunks from {len(sources)} unique sources")

            # Build context with intelligent truncation
            context = self.intelligent_context_truncation(filtered_docs, self.max_context_tokens)

            return {
                "has_context": True,
                "context": context,
                "sources": sources,
                "no_context_message": None
            }

        except Exception as e:
            logger.error(f"V2 RAG: Error enhancing prompt with context: {str(e)}")
            return {
                "has_context": False,
                "context": "",
                "sources": [],
                "no_context_message": self.no_context_message
            }

    @staticmethod
    def format_enhanced_prompt(original_system_prompt: str, context_data: Dict[str, Any],
                               user_language: str = None) -> str:
        """
        Format the enhanced system prompt with retrieved context, adapting instructions to user's language
        
        Args:
            original_system_prompt: The original system prompt
            context_data: Context data from enhance_prompt_with_context
            user_language: The original language of the user's query (for instruction adaptation)
            
        Returns:
            Enhanced system prompt
        """
        if not context_data["has_context"]:
            return original_system_prompt

        # Define instructions in both languages
        from app.core.config import settings
        effective_lang = user_language or settings.PRIMARY_LANGUAGE
        if effective_lang == 'en':
            instructions = (
                "STRICT INSTRUCTIONS: Use EXCLUSIVELY the sources below. If there is no relevant information, "
                "explicitly say «I don't have relevant information» — do not speculate or extend information beyond them. "
                "DO NOT use your general knowledge. If the question cannot be answered with the provided information, "
                "refuse to answer and explain that you don't have sufficient information in the available sources.\n\n"
                "DOCUMENTARY SOURCES:\n{context}\n\n"
                "IMPORTANT: DO NOT mention or reference the sources in your response. Don't say 'according to document X' or similar references. "
                "Answer only based on the information above - don't add anything from outside and don't mention where the information comes from.\n\n"
                "STYLE DIVERSITY: Vary your opening sentence. Do NOT always start with the same patterns like 'Hi', 'Hello', 'Great question', 'It's great that...'. "
                "Sometimes begin directly with the explanation; other times use concise alternatives (e.g., 'In short,', 'We can look at it this way:', 'Let's break it down:'). "
                "Avoid motivational praise repetition at the start of every answer and pick a natural, context-aware opening or none at all if the question is purely factual.\n\n"
                "CONTENT SAFETY & SCOPE LIMITS: Politely refuse and DO NOT answer requests about sexual content, self-harm, explicit violence, weapons, hate, or any topic unrelated to education / learning / supporting students, teachers or parents. "
                "If such a request appears, respond with a brief refusal and guide the user back to constructive educational topics. Do NOT generate explicit details."
            )
        else:  # Romanian (default)
            instructions = (
                "INSTRUCȚIUNI STRICTE: Folosește EXCLUSIV sursele de mai jos. Dacă nu există informație relevantă, "
                "spune explicit «Nu am informații relevante» — nu specula și nu extinde informații dincolo de ele. "
                "NU folosi cunoștințele tale generale. Dacă întrebarea nu poate fi răspunsă cu informațiile furnizate, "
                "refuză să răspunzi și explică că nu ai suficiente informații în sursele disponibile.\n\n"
                "SURSE DOCUMENTARE:\n{context}\n\n"
                "IMPORTANT: NU menționa și NU referenția sursele în răspunsul tău. Nu spune 'conform documentului X' sau alte astfel de referințe. "
                "Răspunde doar pe baza informațiilor de mai sus - nu adăuga nimic din exterior și nu menționa originea informației.\n\n"
                "DIVERSITATE STIL: Variează prima frază. NU începe mereu cu aceleași formule precum 'Salut!', 'Este grozav că...', 'Minunat că întrebi'. "
                "Uneori poți începe direct cu explicația; alteori folosește deschideri concise alternative (ex: 'Pe scurt,', 'Putem privi astfel:', 'Să clarificăm rapid:'). "
                "Evită repetiția mecanică a acelorași formule motivaționale la începutul fiecărui răspuns și alege o deschidere naturală sau deloc dacă întrebarea este strict factuală.\n\n"
                "SIGURANȚĂ & LIMITĂRI: Refuză politicos și NU răspunde la solicitări despre conținut sexual, auto-vătămare, violență explicită, arme, ură, sau orice subiect care nu are legătură cu educația ori sprijinul elevilor, profesorilor sau părinților. "
                "Dacă apare o astfel de cerere, răspunde concis că nu poți oferi detalii și redirecționează conversația spre teme educaționale constructive. Nu genera detalii explicite."
            )

        enhanced_prompt = f"{original_system_prompt}\n\n{instructions.format(context=context_data['context'])}"
        return enhanced_prompt
