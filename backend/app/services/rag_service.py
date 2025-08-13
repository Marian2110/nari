"""
RAG (Retrieval Augmented Generation) service for enhancing LLM responses with document knowledge
"""
import logging
from typing import Dict, Any

from app.services.document_processing_service import DocumentProcessingService

logger = logging.getLogger(__name__)


class RAGService:
    """Service for enhancing chatbot responses with document knowledge"""

    def __init__(self, document_service: DocumentProcessingService):
        """Initialize the RAG service"""
        self.document_service = document_service
        self.top_k_results = 8  # Increased for more options
        
        # IMPROVED THRESHOLDS - much more permissive
        self.similarity_threshold = 0.4  # Reduced from 0.7 - main threshold
        self.follow_up_threshold = 0.25  # Reduced from 0.5 - for follow-ups
        self.high_confidence_threshold = 0.6  # New - for high confidence answers
        self.medium_confidence_threshold = 0.4  # New - for medium confidence
        
        # CONTEXT MANAGEMENT
        self.max_context_tokens = 3000  # Token limit for context

        self.no_context_message = "Nu am găsit informații relevante în documentele mele pentru această întrebare. Te rog să reformulezi sau să încerci o altă întrebare legată de materialele educaționale disponibile."
        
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
    
    def preprocess_query(self, query: str, persona: str = 'elev') -> str:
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
                
        # Add persona-specific context
        if persona in self.persona_context:
            persona_enhancement = self.persona_context[persona]
            enhanced_query = f"{enhanced_query} {persona_enhancement}"
            logger.debug(f"🔍 RAG: Added persona context for '{persona}': '{persona_enhancement}'")
        
        # If query was enhanced, log the improvement
        if enhanced_query != original_query:
            logger.info(f"🔍 RAG: Query enhanced from '{original_query[:50]}...' to include educational context")
            logger.info(f"🔍 RAG: Enhanced query: '{enhanced_query[:100]}{'...' if len(enhanced_query) > 100 else ''}'")
        else:
            logger.info(f"🔍 RAG: Query not enhanced - no matching patterns found for: '{query[:50]}{'...' if len(query) > 50 else ''}'")
            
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
    
    async def advanced_query_processing(self, query: str, persona: str = 'elev', use_hybrid: bool = True) -> Dict[str, Any]:
        """Advanced query processing cu toate funcționalitățile Phase 2
        
        Args:
            query: Query original
            persona: Persona utilizatorului
            use_hybrid: Activează hybrid search
            
        Returns:
            Dictionary cu rezultate procesate și metadate
        """
        logger.info(f"🚀 RAG: Starting advanced query processing for: '{query[:50]}{'...' if len(query) > 50 else ''}'")
        
        # STEP 1: Query Preprocessing
        enhanced_query = self.preprocess_query(query, persona)
        
        # STEP 2: Query Expansion with Synonyms
        expanded_query = self.expand_query_with_synonyms(enhanced_query)
        
        # STEP 3: Vector Similarity Search
        vector_results = self.document_service.search_documents(expanded_query, k=self.top_k_results)
        logger.info(f"🚀 RAG: Vector search returned {len(vector_results)} results")
        
        if not use_hybrid:
            # Return vector results only
            return {
                'results': vector_results,
                'method': 'vector_only',
                'original_query': query,
                'enhanced_query': enhanced_query,
                'expanded_query': expanded_query
            }
        
        # STEP 4: Keyword Extraction for Hybrid Search
        keywords = self.extract_keywords(query)
        
        # STEP 5: Simulate Keyword Matching (basic implementation)
        # În producție, aceasta ar trebui să fie o căutare reală în text
        keyword_results = []
        if keywords:
            for doc in vector_results:
                # Calculate keyword score based on term frequency
                content_lower = doc['content'].lower()
                keyword_score = 0.0
                
                for keyword in keywords:
                    if keyword in content_lower:
                        # Simple TF calculation
                        tf = content_lower.count(keyword) / len(content_lower.split())
                        keyword_score += tf * 0.5  # Weight factor
                
                # Normalize keyword score
                if keyword_score > 0:
                    doc_copy = doc.copy()
                    doc_copy['keyword_score'] = min(keyword_score, 1.0)  # Cap at 1.0
                    keyword_results.append(doc_copy)
        
        logger.info(f"🚀 RAG: Keyword matching found {len(keyword_results)} results")
        
        # STEP 6: Hybrid Search Combination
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
            'enhanced_query': enhanced_query,
            'expanded_query': expanded_query,
            'keywords': keywords,
            'vector_count': len(vector_results),
            'keyword_count': len(keyword_results)
        }
    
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
                    logger.info(f"📏 RAG: Truncated document chunk to fit token limit")
                
                # Stop processing more documents
                break
                
            context_parts.append(f"{doc_header}{content}")
            estimated_tokens += total_doc_tokens
            
        final_context = "\n\n".join(context_parts)
        logger.info(f"📏 RAG: Context built with {len(context_parts)} chunks (~{estimated_tokens} tokens), {truncated_count} truncated")
        
        return final_context

    async def enhance_prompt_with_context(self, query: str, persona: str = 'elev') -> Dict[str, Any]:
        """
        Enhance the prompt with relevant context from the vector store

        Args:
            query: The user's question
            persona: The user persona (elev, profesor, parinte)

        Returns:
            Dictionary with enhanced system prompt and context used
        """
        logger.info(f"🤖 RAG: Starting context enhancement for query: '{query[:100]}{'...' if len(query) > 100 else ''}'")
        
        try:
            # ADVANCED QUERY PROCESSING - Phase 2 features
            processed_query = await self.advanced_query_processing(query, persona)
            
            relevant_docs = processed_query['results']
            logger.debug(f"🤖 RAG: Found {len(relevant_docs)} documents from similarity search")

            # ENHANCED LOGGING for debugging
            if relevant_docs:
                scores = [doc["score"] for doc in relevant_docs]
                logger.info(f"🤖 RAG: Score distribution: max={max(scores):.3f}, min={min(scores):.3f}, avg={sum(scores)/len(scores):.3f}")
                
                # Log confidence tiers
                high_conf = [doc for doc in relevant_docs if doc["score"] >= self.high_confidence_threshold]
                medium_conf = [doc for doc in relevant_docs if doc["score"] >= self.medium_confidence_threshold]
                logger.info(f"🤖 RAG: Confidence tiers - High: {len(high_conf)}, Medium: {len(medium_conf)}, Total: {len(relevant_docs)}")
            
            filtered_docs = [doc for doc in relevant_docs if doc["score"] >= self.similarity_threshold]
            logger.info(f"🤖 RAG: {len(filtered_docs)} of {len(relevant_docs)} documents passed similarity threshold ({self.similarity_threshold})")
            
            # Log threshold filtering details if no docs pass
            if relevant_docs and not filtered_docs:
                max_score = max(doc["score"] for doc in relevant_docs)
                logger.warning(f"🤖 RAG: ⚠️  All documents below threshold! Highest score: {max_score:.3f} vs required {self.similarity_threshold}")
                logger.info(f"🤖 RAG: 💡 Consider lowering threshold or improving query preprocessing")

            if not filtered_docs:
                logger.info(f"🤖 RAG: No relevant documents found for query - returning no-context response")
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
                    
            logger.info(f"🤖 RAG: Successfully enhanced context with {len(filtered_docs)} chunks from {len(sources)} unique sources")

            # INTELLIGENT CONTEXT TRUNCATION
            context = self.intelligent_context_truncation(filtered_docs, self.max_context_tokens)

            return {
                "has_context": True,
                "context": context,
                "sources": sources,
                "no_context_message": None
            }

        except Exception as e:
            logger.error(f"❌ RAG: Error enhancing prompt with context: {str(e)}")
            return {
                "has_context": False,
                "context": "",
                "sources": [],
                "no_context_message": self.no_context_message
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
                          f"INSTRUCȚIUNI IMPORTANTE: Răspunde EXCLUSIV pe baza informațiilor furnizate în CONTEXT. " \
                          f"NU folosi cunoștințele generale sau informații care nu se găsesc în context. " \
                          f"Dacă informațiile din context nu sunt suficiente pentru a răspunde la întrebare, " \
                          f"spune direct că nu ai informații disponibile pentru a răspunde.\n\n" \
                          f"CONTEXT:\n{context_data['context']}\n\n" \
                          f"Menționează sursa în răspunsul tău într-un mod natural, de exemplu 'Conform [sursa],...'. " \
                          f"Răspunde în stilul personajului specificat în prompt-ul inițial, dar STRICT cu informațiile din CONTEXT."

        return enhanced_prompt

    async def enhance_prompt_with_conversation_context(
            self, 
            query: str, 
            conversation_messages: list, 
            previous_sources: list = None,
            persona: str = 'elev'
    ) -> Dict[str, Any]:
        """
        Enhanced context retrieval that considers conversation flow.
        
        Args:
            query: Current user question
            conversation_messages: Previous messages in the conversation
            previous_sources: Sources used in previous responses
            
        Returns:
            Dictionary with enhanced context and conversation-aware logic
        """
        logger.info(f"🤖 RAG: Starting conversation-aware context enhancement for query: '{query[:100]}{'...' if len(query) > 100 else ''}'")
        
        try:
            # Check if this is the first message in conversation
            user_messages = [msg for msg in conversation_messages if msg.get('role') == 'user']
            is_first_question = len(user_messages) <= 1
            logger.debug(f"🤖 RAG: Is first question: {is_first_question} (total user messages: {len(user_messages)})")
            logger.debug(f"🤖 RAG: Previous sources available: {len(previous_sources) if previous_sources else 0}")
            
            # Get current context
            current_context = await self.enhance_prompt_with_context(query, persona)
            
            # If first question and no context found, return no-context response
            if is_first_question and not current_context["has_context"]:
                logger.info(f"🤖 RAG: First question without context - returning no-context response")
                return current_context
            
            # For follow-up questions, be more lenient
            if not is_first_question:
                logger.debug(f"🤖 RAG: Processing follow-up question")
                
                # If we have context from current query, use it
                if current_context["has_context"]:
                    logger.info(f"🤖 RAG: Follow-up question found new context with {len(current_context['sources'])} sources")
                    return current_context
                
                # Check if we can use relaxed threshold for follow-ups
                logger.debug(f"🤖 RAG: Trying relaxed threshold ({self.follow_up_threshold}) for follow-up question")
                relevant_docs = self.document_service.search_documents(query, k=self.top_k_results)
                relaxed_docs = [doc for doc in relevant_docs if doc["score"] >= self.follow_up_threshold]
                logger.debug(f"🤖 RAG: {len(relaxed_docs)} documents passed relaxed threshold")
                
                if relaxed_docs:
                    sources = []
                    seen_sources = set()
                    for doc in relaxed_docs:
                        source_name = doc.get("source", "unknown")
                        if source_name not in seen_sources:
                            sources.append({
                                "filename": source_name,
                                "content": doc["content"],
                                "score": doc["score"]
                            })
                            seen_sources.add(source_name)
                    
                    logger.info(f"🤖 RAG: Follow-up question enhanced with relaxed context: {len(relaxed_docs)} chunks from {len(sources)} sources")
                    
                    context = "\n\n".join([f"Document: {doc.get('source', 'unknown')}\nContent: {doc['content']}"
                                           for doc in relaxed_docs])
                    
                    return {
                        "has_context": True,
                        "context": context,
                        "sources": sources,
                        "no_context_message": None,
                        "is_follow_up": True
                    }
                
                # If we have previous sources, allow conversation to continue
                if previous_sources:
                    logger.info(f"🤖 RAG: Allowing conversation to continue based on {len(previous_sources)} previous sources")
                    return {
                        "has_context": False,
                        "context": "",
                        "sources": [],
                        "allow_conversation": True,  # Signal to allow LLM to respond
                        "is_follow_up": True,
                        "no_context_message": None
                    }
                    
                logger.debug(f"🤖 RAG: Follow-up question has no context and no previous sources - falling back to standard behavior")
            
            # Fallback to standard behavior
            logger.debug(f"🤖 RAG: Using standard context behavior")
            return current_context
            
        except Exception as e:
            logger.error(f"❌ RAG: Error in conversation context enhancement: {str(e)}")
            return {
                "has_context": False,
                "context": "",
                "sources": [],
                "no_context_message": self.no_context_message
            }
            
    def format_conversation_prompt(
            self, 
            original_system_prompt: str, 
            context_data: Dict[str, Any], 
            conversation_messages: list
    ) -> str:
        """
        Format prompt for conversation context, considering follow-up questions.
        
        Args:
            original_system_prompt: Original system prompt
            context_data: Context data from conversation enhancement
            conversation_messages: Previous conversation messages
            
        Returns:
            Enhanced system prompt for conversation
        """
        if context_data.get("has_context"):
            # Standard RAG response with context
            base_instruction = "EXCLUSIV pe baza informațiilor furnizate în CONTEXT" if not context_data.get("is_follow_up") else "prioritar pe baza informațiilor din CONTEXT, dar poți să elaborezi logic pe tema discutată"
            
            enhanced_prompt = f"{original_system_prompt}\n\n" \
                              f"INSTRUCȚIUNI IMPORTANTE: Răspunde {base_instruction}. " \
                              f"Dacă informațiile din context nu sunt suficiente pentru a răspunde la întrebare, " \
                              f"spune direct că nu ai informații disponibile pentru a răspunde.\n\n" \
                              f"CONTEXT:\n{context_data['context']}\n\n" \
                              f"Menționează sursa în răspunsul tău într-un mod natural, de exemplu 'Conform [sursa],...'. " \
                              f"Răspunde în stilul personajului specificat în prompt-ul inițial."
            
            return enhanced_prompt
            
        elif context_data.get("allow_conversation"):
            # Allow conversation to continue for follow-ups
            enhanced_prompt = f"{original_system_prompt}\n\n" \
                              f"INSTRUCȚIUNI: Aceasta este o întrebare de continuare a conversației. " \
                              f"Răspunde în contextul discuției anterioare, menținând consistența cu informațiile " \
                              f"prezentate anterior. Dacă întrebarea iese din domeniul materialelor educaționale, " \
                              f"redirecționează politicos conversația înapoi la subiectul principal."
            
            return enhanced_prompt
        
        return original_system_prompt
