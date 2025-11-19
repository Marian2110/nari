import logging
from typing import Dict, Any, Optional

import redis

from app.application.services.document_query_service import DocumentQueryService

logger = logging.getLogger(__name__)


class RAGService:
    def __init__(self, query_service: DocumentQueryService, redis_client: Optional[redis.Redis] = None):
        """Initialize the RAG service"""
        self.query_service = query_service
        self.redis_client = redis_client
        self.top_k_results = 4

        # SIMILARITY THRESHOLDS (Optimized pentru performanță)
        self.similarity_threshold = 0.50  # Redus de la 0.55
        self.high_confidence_threshold = 0.70  # Redus de la 0.75
        self.medium_confidence_threshold = 0.50  # Redus de la 0.55

        # MARGIN RULE for ambiguity detection (Relaxed)
        self.margin_threshold = 0.01  # Redus de la 0.02 pentru mai puține rejections

        # CONTEXT MANAGEMENT
        self.max_context_tokens = 1500

        self.no_context_message = ("Nu am suficiente informații pentru a răspunde la această întrebare. "
                                   "Te rog să reformulezi întrebarea sau să încerci o altă întrebare legată "
                                   "de subiectele educaționale pe care le cunosc.")

        # QUERY PREPROCESSING - Educational patterns (preserved)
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

        # PERSONA CONTEXT (preserved)
        self.persona_context = {
            'elev': 'explicație simplă exemple practice exerciții',
            'profesor': 'metodologie pedagogică resurse didactice strategii predare',
            'parinte': 'ghidare sprijin acasă progres dezvoltare copil'
        }

        # QUERY EXPANSION - Synonyms (preserved)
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

    def get_persona_context(self, persona: str) -> str:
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

    def preprocess_query(self, query: str, persona: str = 'elev') -> str:
        enhanced_query = query.lower()
        original_query = query

        logger.debug(f"RAG: Preprocessing query for persona '{persona}': '{query[:100]}...'")

        # Add educational context based on patterns only if query contains educational patterns
        for pattern, enhancement in self.educational_patterns.items():
            if pattern in enhanced_query:
                enhanced_query = f"{original_query} {enhancement}"
                logger.debug(f"RAG: Enhanced query with pattern '{pattern}' -> added '{enhancement}'")
                break


        return enhanced_query if enhanced_query != original_query else original_query

    def expand_query_with_synonyms(self, query: str, max_expansions: int = 2) -> str:
        expanded_terms = set()  # Use set to avoid duplicate synonyms
        query_lower = query.lower()
        matched_terms = []
        
        logger.debug(f"RAG: Query expansion input: '{query}'")

        import re
        
        for term, synonyms in self.educational_synonyms.items():
            # Use word boundary regex to match whole words only
            pattern = r'\b' + re.escape(term) + r'\b'
            if re.search(pattern, query_lower):
                # Only add synonyms that are not already in the query
                selected_synonyms = []
                for syn in synonyms[:max_expansions]:
                    syn_pattern = r'\b' + re.escape(syn.lower()) + r'\b'
                    if not re.search(syn_pattern, query_lower):
                        selected_synonyms.append(syn)
                
                if selected_synonyms:
                    expanded_terms.update(selected_synonyms)
                    matched_terms.append(term)
                    logger.info(f"RAG: Expanded '{term}' with synonyms: {selected_synonyms}")

        if expanded_terms:
            expanded_query = f"{query} {' '.join(expanded_terms)}"
            
            # Limit final query length to avoid overly long queries
            if len(expanded_query) > 500:
                expanded_query = expanded_query[:500].rstrip()
            
            logger.info(f"RAG: Query expansion applied: '{', '.join(matched_terms)}' → +{len(expanded_terms)} synonyms")
            return expanded_query
        else:
            return query

    @staticmethod
    def extract_keywords(query: str, min_length: int = 3) -> list:
        import re
        words = re.findall(r'\b\w+\b', query.lower())
        stopwords = {
            'și', 'sau', 'dar', 'că', 'de', 'la', 'în', 'cu', 'pe', 'pentru',
            'din', 'prin', 'către', 'despre', 'după', 'înainte', 'între',
            'acest', 'această', 'acestea', 'aceste', 'un', 'una', 'unei',
            'ce', 'cum', 'când', 'unde', 'cine', 'care', 'al', 'a', 'ai', 'ale'
        }
        keywords = [word for word in words if len(word) >= min_length and word not in stopwords]
        logger.debug(f"RAG: Extracted {len(keywords)} keywords from query: {keywords}")
        return keywords

    def apply_margin_rule(self, documents: list) -> list:
        if len(documents) < 2:
            return documents
        top_score = documents[0]['score']
        second_score = documents[1]['score']
        if top_score < self.similarity_threshold:
            logger.debug(f"RAG: Top score {top_score:.3f} below threshold {self.similarity_threshold}")
            return []
        margin = top_score - second_score
        if margin < self.margin_threshold:
            top_vector_score = documents[0].get('vector_score', top_score)
            if top_vector_score >= 0.85 or top_score >= self.high_confidence_threshold:
                return documents
            high_confidence_docs = [doc for doc in documents if doc['score'] >= self.high_confidence_threshold]
            if not high_confidence_docs:
                return []
            return high_confidence_docs
        return documents

    def apply_advanced_filtering(self, documents: list) -> list:
        if not documents:
            return documents
        sorted_docs = sorted(documents, key=lambda x: x['score'], reverse=True)
        margin_filtered = self.apply_margin_rule(sorted_docs)
        if not margin_filtered:
            return []
        threshold_filtered = [doc for doc in margin_filtered if doc['score'] >= self.similarity_threshold]
        if not threshold_filtered:
            max_score = max(doc['score'] for doc in margin_filtered) if margin_filtered else 0
            logger.warning(
                f"RAG: All documents below threshold! Max score: {max_score:.3f} vs required {self.similarity_threshold}")
            return []
        if len(threshold_filtered) > 1:
            high_quality_docs = [doc for doc in threshold_filtered if doc['score'] >= self.high_confidence_threshold]
            if len(high_quality_docs) >= 1:
                return high_quality_docs
        return threshold_filtered

    @staticmethod
    def intelligent_context_truncation(filtered_docs: list, max_tokens: int = 3000) -> str:
        sorted_docs = sorted(filtered_docs, key=lambda x: x['score'], reverse=True)
        context_parts = []
        estimated_tokens = 0
        for doc in sorted_docs:
            content = doc['content']
            source = doc.get('source', 'unknown')
            doc_header = f"Document: {source}\nContent: "
            content_tokens = len(content) // 4
            header_tokens = len(doc_header) // 4
            total_doc_tokens = content_tokens + header_tokens
            if estimated_tokens + total_doc_tokens > max_tokens:
                continue
            context_parts.append(f"{doc_header}{content}")
            estimated_tokens += total_doc_tokens
        final_context = "\n\n".join(context_parts)
        return final_context

    def simple_query_processing(self, query: str, persona: str = 'elev', use_hybrid: bool = True) -> Dict[str, Any]:
        logger.debug(f"RAG: Starting simplified query processing for: '{query[:50]}...'")
        enhanced_query = self.preprocess_query(query, persona)
        expanded_query = self.expand_query_with_synonyms(enhanced_query)
        vector_results = self.query_service.search_documents(expanded_query, k=self.top_k_results)
        logger.info(f"RAG: Retrieved {len(vector_results)} documents from vector search")
        if not use_hybrid:
            return {
                'results': vector_results,
                'method': 'vector_only',
                'original_query': query,
                'processed_query': expanded_query
            }
        hybrid_results = vector_results
        return {
            'results': hybrid_results,
            'method': 'vector_only',
            'original_query': query,
            'processed_query': expanded_query,
            'vector_count': len(vector_results)
        }

    def enhance_prompt_with_context(
        self, query: str, persona: str, context_messages: list = None
    ) -> Dict[str, Any]:
        """
        Build retrieval-augmented context for a user query.

        Args:
            query: User's query
            persona: User persona (elev, profesor, parinte)
            context_messages: Recent conversation history for query reformulation

        Returns a dict with:
        - has_context: bool
        - context: concatenated relevant chunks (complete docs, truncated by token budget)
        - sources: unique source entries (filename, score, content)
        - no_context_message: fallback message when nothing passes filters
        """
        logger.debug(f"RAG: Starting context enhancement for query: '{query[:100]}...'")
        try:
            processed_query = self.simple_query_processing(query, persona, use_hybrid=True)
            relevant_docs = processed_query['results']
            filtered_docs = self.apply_advanced_filtering(relevant_docs)

            # If no results and we have context, try query reformulation
            if not filtered_docs and context_messages:
                logger.debug(
                    "RAG: No initial results found, attempting query reformulation with context"
                )
                reformulated_query = self._reformulate_query_with_context(
                    query, context_messages
                )
                if reformulated_query != query:
                    logger.info(f"RAG: Reformulated query: '{reformulated_query}'")
                    retry_processed = self.simple_query_processing(
                        reformulated_query, persona, use_hybrid=True
                    )
                    retry_filtered = self.apply_advanced_filtering(
                        retry_processed["results"]
                    )
                    if retry_filtered:
                        filtered_docs = retry_filtered

            if not filtered_docs:
                return {
                    "has_context": False,
                    "context": "",
                    "sources": [],
                    "no_context_message": self.no_context_message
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
            context = self.intelligent_context_truncation(filtered_docs, self.max_context_tokens)
            return {
                "has_context": True,
                "context": context,
                "sources": sources,
                "no_context_message": None
            }
        except Exception as e:
            logger.error(f"RAG: Error enhancing prompt with context: {str(e)}")
            return {
                "has_context": False,
                "context": "",
                "sources": [],
                "no_context_message": self.no_context_message
            }

    def _reformulate_query_with_context(
        self, query: str, context_messages: list
    ) -> str:
        """
        Reformulate query using conversation context when initial search fails.

        Args:
            query: Original user query
            context_messages: Recent conversation history

        Returns:
            Reformulated query or original query if no improvement possible
        """
        if not context_messages or len(context_messages) == 0:
            return query

        # Extract recent relevant context (last 3 messages)
        recent_context = []
        for msg in context_messages[-3:]:
            if msg.get("role") in ["user", "assistant"] and msg.get("content"):
                content = msg["content"].strip()
                if len(content) > 10:  # Avoid very short messages
                    recent_context.append(f"{msg['role']}: {content}")

        if not recent_context:
            return query

        # Simple reformulation patterns
        reformulated = query

        # If query is very short, try to add context from previous messages
        if len(query.split()) <= 3:
            logger.debug("RAG: Short query detected, adding context from conversation")
            context_text = " ".join(recent_context)

            # Look for educational keywords in context
            educational_terms = [
                "concept",
                "definiție",
                "explicație",
                "exemplu",
                "diferență",
                "avantaj",
                "dezavantaj",
                "metodă",
                "proces",
                "teorie",
            ]

            found_terms = [
                term for term in educational_terms if term in context_text.lower()
            ]

            if found_terms:
                reformulated = f"{query} {' '.join(found_terms[:2])}"

        # Add subject context if conversation mentions specific topics
        subjects = [
            "matematică",
            "română",
            "istorie",
            "geografie",
            "fizică",
            "chimie",
            "biologie",
            "informatică",
            "engleză",
            "franceză",
            "germană",
        ]

        context_text_lower = " ".join(recent_context).lower()
        found_subjects = [subj for subj in subjects if subj in context_text_lower]

        if found_subjects and found_subjects[0] not in reformulated.lower():
            reformulated = f"{reformulated} {found_subjects[0]}"

        logger.debug(f"RAG: Query reformulation: '{query}' -> '{reformulated}'")
        return reformulated

    @staticmethod
    def format_enhanced_prompt(original_system_prompt: str, context_data: Dict[str, Any]) -> str:
        if not context_data["has_context"]:
            return original_system_prompt
        instructions = (
            "Use ONLY these sources. If not relevant: \"I don't have that information.\"\n\n"
            "If asked about your sources or where you got the information from, respond generally "
            "that you're using educational content without specifying any document names. "
        )
        context_section = context_data.get("context", "")
        return f"{original_system_prompt}\n\n{instructions}\n\n{context_section}"
