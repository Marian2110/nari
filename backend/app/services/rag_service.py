"""
RAG (Retrieval Augmented Generation) service for enhancing LLM responses with document knowledge
"""
import logging
from typing import Dict, Any

from app.services.document_service import DocumentProcessingService

logger = logging.getLogger(__name__)


class RAGService:
    """Service for enhancing chatbot responses with document knowledge"""

    def __init__(self, document_service: DocumentProcessingService):
        """Initialize the RAG service"""
        self.document_service = document_service
        self.top_k_results = 5
        self.similarity_threshold = 0.7
        self.follow_up_threshold = 0.5  # Lower threshold for follow-up questions

        self.no_context_message = "Nu am găsit informații relevante în documentele mele pentru această întrebare. Te rog să reformulezi sau să încerci o altă întrebare legată de materialele educaționale disponibile."

    async def enhance_prompt_with_context(self, query: str) -> Dict[str, Any]:
        """
        Enhance the prompt with relevant context from the vector store

        Args:
            query: The user's question

        Returns:
            Dictionary with enhanced system prompt and context used
        """
        logger.info(f"🤖 RAG: Starting simple context enhancement for query: '{query[:100]}{'...' if len(query) > 100 else ''}'")
        
        try:
            relevant_docs = self.document_service.similarity_search(query, k=self.top_k_results)
            logger.debug(f"🤖 RAG: Found {len(relevant_docs)} documents from similarity search")

            filtered_docs = [doc for doc in relevant_docs if doc["score"] >= self.similarity_threshold]
            logger.info(f"🤖 RAG: {len(filtered_docs)} of {len(relevant_docs)} documents passed similarity threshold ({self.similarity_threshold})")
            
            # Log threshold filtering details if no docs pass
            if relevant_docs and not filtered_docs:
                max_score = max(doc["score"] for doc in relevant_docs)
                logger.info(f"🤖 RAG: All documents below threshold - highest score was {max_score:.3f} vs required {self.similarity_threshold}")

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
                source_name = doc["metadata"]["source"]
                if source_name not in seen_sources:
                    sources.append({
                        "filename": source_name,
                        "content": doc["content"],
                        "score": doc["score"]
                    })
                    seen_sources.add(source_name)
                    
            logger.info(f"🤖 RAG: Successfully enhanced context with {len(filtered_docs)} chunks from {len(sources)} unique sources")

            context = "\n\n".join([f"Document: {doc['metadata']['source']}\nContent: {doc['content']}"
                                   for doc in filtered_docs])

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
            previous_sources: list = None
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
            current_context = await self.enhance_prompt_with_context(query)
            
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
                relevant_docs = self.document_service.similarity_search(query, k=self.top_k_results)
                relaxed_docs = [doc for doc in relevant_docs if doc["score"] >= self.follow_up_threshold]
                logger.debug(f"🤖 RAG: {len(relaxed_docs)} documents passed relaxed threshold")
                
                if relaxed_docs:
                    sources = []
                    seen_sources = set()
                    for doc in relaxed_docs:
                        source_name = doc["metadata"]["source"]
                        if source_name not in seen_sources:
                            sources.append({
                                "filename": source_name,
                                "content": doc["content"],
                                "score": doc["score"]
                            })
                            seen_sources.add(source_name)
                    
                    logger.info(f"🤖 RAG: Follow-up question enhanced with relaxed context: {len(relaxed_docs)} chunks from {len(sources)} sources")
                    
                    context = "\n\n".join([f"Document: {doc['metadata']['source']}\nContent: {doc['content']}"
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
