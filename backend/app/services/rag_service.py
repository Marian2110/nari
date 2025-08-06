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

        self.no_context_message = "Nu am găsit informații relevante în documentele mele pentru această întrebare. Te rog să reformulezi sau să încerci o altă întrebare legată de materialele educaționale disponibile."

    async def enhance_prompt_with_context(self, query: str) -> Dict[str, Any]:
        """
        Enhance the prompt with relevant context from the vector store

        Args:
            query: The user's question

        Returns:
            Dictionary with enhanced system prompt and context used
        """
        try:
            relevant_docs = self.document_service.similarity_search(query, k=self.top_k_results)

            filtered_docs = [doc for doc in relevant_docs if doc["score"] >= self.similarity_threshold]

            if not filtered_docs:
                logger.info(f"No relevant documents found for query: {query}")
                return {
                    "has_context": False,
                    "context": "",
                    "sources": [],
                    "no_context_message": self.no_context_message
                }

            sources = []
            for doc in filtered_docs:
                if doc["metadata"]["source"] not in sources:
                    sources.append(doc["metadata"]["source"])

            context = "\n\n".join([f"Document: {doc['metadata']['source']}\nContent: {doc['content']}"
                                   for doc in filtered_docs])

            return {
                "has_context": True,
                "context": context,
                "sources": sources,
                "no_context_message": None
            }

        except Exception as e:
            logger.error(f"Error enhancing prompt with context: {str(e)}")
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
