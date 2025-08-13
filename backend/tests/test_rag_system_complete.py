#!/usr/bin/env python3
"""
Script complet pentru testarea sistemului RAG avansat
Testează toate componentele Phase 1 + Phase 2 într-un scenariu realist
"""

import pytest
import asyncio
from unittest.mock import MagicMock

from app.services.document_processing_service import DocumentProcessingService
from app.services.rag_service import RAGService


class TestCompleteRAGSystem:
    """Test suite complet pentru sistemul RAG avansat."""

    @pytest.fixture
    def mock_document_service(self):
        """Mock pentru DocumentProcessingService cu date realiste."""
        service = MagicMock(spec=DocumentProcessingService)
        
        # Mock realistic educational documents
        realistic_docs = [
            {
                "content": "Motivarea elevilor în sala de clasă este crucială pentru succesul educațional. "
                          "Profesorii pot folosi diverse strategii: recompense pozitive, feedback constructiv, "
                          "activități interactive și crearea unui mediu sigur. Un climat prietenos se bazează "
                          "pe respectul mutual între cadrul didactic și studenți.",
                "metadata": {"source": "motivatie_educationala.pdf"},
                "score": 0.78
            },
            {
                "content": "Relațiile pozitive între profesor și elevi influențează semnificativ performanța academică. "
                          "Comunicarea deschisă, empatia și înțelegerea nevoilor individuale ale cursanților "
                          "contribuie la atmosfera pozitivă în clasă. Metodele pedagogice moderne încurajează "
                          "participarea activă și colaborarea.",
                "metadata": {"source": "relatii_profesor_elev.pdf"},
                "score": 0.72
            },
            {
                "content": "Strategii pentru dezvoltarea unui mediu de învățare colaborativ includ lucrul în echipă, "
                          "proiecte comune și discuții ghidate. Elevii învață mai eficient într-un cadru "
                          "care le permite să își exprime opiniile și să primească sprijin din partea "
                          "colegilor și a profesorului.",
                "metadata": {"source": "mediu_colaborativ.pdf"},
                "score": 0.68
            },
            {
                "content": "Tehnici de evaluare formativă ajută la monitorizarea progresului elevilor și oferă "
                          "feedback continuu. Testarea frecventă, rubricile clare și autoevaluarea "
                          "dezvoltă autonomia în învățare și responsabilitatea studenților față de "
                          "propriul progres academic.",
                "metadata": {"source": "evaluare_formativa.pdf"},
                "score": 0.64
            }
        ]
        
        service.similarity_search = MagicMock(return_value=realistic_docs)
        return service

    @pytest.fixture
    def rag_system(self, mock_document_service):
        """RAGService complet configurat pentru teste."""
        return RAGService(document_service=mock_document_service)

    def test_system_initialization(self, rag_system):
        """Test inițializarea sistemului cu toate componentele Phase 2."""
        # Verifică că toate threshold-urile sunt configurate corect
        assert rag_system.similarity_threshold == 0.4
        assert rag_system.follow_up_threshold == 0.25
        assert rag_system.high_confidence_threshold == 0.6
        assert rag_system.medium_confidence_threshold == 0.4
        
        # Verifică că dicționarele de expansiune sunt populate
        assert len(rag_system.educational_synonyms) >= 10
        assert len(rag_system.contextual_terms) >= 5
        assert len(rag_system.educational_patterns) >= 10
        
        # Verifică că persona contexts sunt configurate
        assert "elev" in rag_system.persona_context
        assert "profesor" in rag_system.persona_context
        assert "parinte" in rag_system.persona_context

    @pytest.mark.asyncio
    async def test_complete_teacher_workflow(self, rag_system, mock_document_service):
        """Test workflow complet pentru un profesor."""
        
        # Scenariul: Profesor întreabă despre motivarea elevilor
        query = "Cum pot să motivez mai bine elevii pentru a crea un climat prietenos?"
        persona = "profesor"
        
        # Test advanced query processing
        processed = await rag_system.advanced_query_processing(query, persona, use_hybrid=True)
        
        assert processed["method"] in ["hybrid", "vector_fallback"]
        assert processed["original_query"] == query
        assert "enhanced_query" in processed
        assert "expanded_query" in processed
        assert "keywords" in processed
        assert len(processed["results"]) >= 3  # Should find relevant docs
        
        # Test context enhancement
        context_result = await rag_system.enhance_prompt_with_context(query, persona)
        
        assert context_result["has_context"] is True
        assert len(context_result["sources"]) >= 3
        assert "motivare" in context_result["context"].lower() or "climat" in context_result["context"].lower()
        
        # Test prompt formatting
        system_prompt = "You are Narada, a professional educational assistant for teachers."
        enhanced_prompt = rag_system.format_enhanced_prompt(system_prompt, context_result)
        
        assert system_prompt in enhanced_prompt
        assert "CONTEXT:" in enhanced_prompt
        assert "metodologie" in enhanced_prompt.lower() or "pedagogic" in enhanced_prompt.lower()  # Check for pedagogical content

    @pytest.mark.asyncio
    async def test_complete_student_workflow(self, rag_system, mock_document_service):
        """Test workflow complet pentru un elev."""
        
        query = "Ce este important pentru o relație bună cu profesorul?"
        persona = "elev"
        
        # Mock docs cu scoruri mai mici pentru a testa threshold-urile
        mock_document_service.similarity_search.return_value = [
            {
                "content": "Respectul mutual și comunicarea deschisă sunt fundamentale în relația elev-profesor.",
                "metadata": {"source": "respect_comunicare.pdf"},
                "score": 0.45  # Peste threshold-ul de 0.4
            }
        ]
        
        context_result = await rag_system.enhance_prompt_with_context(query, persona)
        
        assert context_result["has_context"] is True
        # Check that we have context - the actual content will be the mock document content
        assert "respect" in context_result["context"].lower() or "comunicare" in context_result["context"].lower()

    def test_query_expansion_comprehensive(self, rag_system):
        """Test comprehensiv pentru expansiunea query-urilor."""
        
        test_cases = [
            {
                "query": "Profesorul motivează elevii",
                "expected_expansions": ["cadru didactic", "educator", "studenți", "cursanți"]
            },
            {
                "query": "Climat prietenos în școală",
                "expected_expansions": ["atmosferă", "mediu", "pozitiv", "plăcut", "instituție educațională"]
            },
            {
                "query": "Metodă de evaluare",
                "expected_expansions": ["tehnică", "procedură", "notare", "apreciere"]
            }
        ]
        
        for case in test_cases:
            expanded = rag_system.expand_query_with_synonyms(case["query"])
            
            # Cel puțin unul din expansion-urile așteptate ar trebui să fie prezent
            found_expansions = [exp for exp in case["expected_expansions"] if exp in expanded]
            assert len(found_expansions) >= 1, f"No expansions found for '{case['query']}' in '{expanded}'"

    def test_hybrid_search_comprehensive(self, rag_system):
        """Test comprehensiv pentru hybrid search."""
        
        # Simulează rezultate realiste
        vector_results = [
            {
                "content": "Motivarea elevilor prin activități interactive și feedback pozitiv.",
                "metadata": {"source": "motivatie_interactiva.pdf"},
                "score": 0.7
            },
            {
                "content": "Strategii de comunicare eficientă în sala de clasă.",
                "metadata": {"source": "comunicare_clasa.pdf"},
                "score": 0.6
            }
        ]
        
        keyword_results = [
            {
                "content": "Motivarea elevilor prin activități interactive și feedback pozitiv.",
                "metadata": {"source": "motivatie_interactiva.pdf"},
                "keyword_score": 0.8  # High keyword match
            }
        ]
        
        hybrid_results = rag_system.hybrid_search(vector_results, keyword_results, alpha=0.7)
        
        assert len(hybrid_results) == 2
        
        # First result should have highest combined score
        first_result = hybrid_results[0]
        assert "vector_score" in first_result
        assert "keyword_score" in first_result
        assert first_result["score"] > 0.7  # Should be boosted by keyword match

    @pytest.mark.asyncio
    async def test_conversation_flow_complete(self, rag_system, mock_document_service):
        """Test flow complet de conversație cu context awareness."""
        
        # Simulează o conversație educațională realistă
        conversation_messages = [
            {"role": "user", "content": "Cum pot motiva elevii?"},
            {"role": "assistant", "content": "Pentru motivarea elevilor, poți folosi..."},
            {"role": "user", "content": "Care sunt tehnicile concrete?"},
            {"role": "assistant", "content": "Tehnicile concrete includ..."},
            {"role": "user", "content": "Poți să dai exemple practice?"}
        ]
        
        previous_sources = [
            {"filename": "motivatie_elevi.pdf", "content": "Strategii de motivare..."}
        ]
        
        query = "Poți să dai exemple practice?"
        
        # Mock răspuns pentru follow-up cu threshold relaxat
        mock_document_service.similarity_search.return_value = [
            {
                "content": "Exemple practice de motivare: jocuri educaționale, competiții prietenoase...",
                "metadata": {"source": "exemple_motivare.pdf"},
                "score": 0.3  # Sub threshold-ul principal dar peste follow-up
            }
        ]
        
        result = await rag_system.enhance_prompt_with_conversation_context(
            query, conversation_messages, previous_sources, persona="profesor"
        )
        
        # Ar trebui să permită conversația să continue pe baza contextului anterior
        assert "has_context" in result
        assert "allow_conversation" in result or result["has_context"]

    def test_intelligent_context_management(self, rag_system):
        """Test management inteligent al contextului și truncherii."""
        
        # Simulează documente mari pentru testarea truncation
        large_docs = [
            {
                "content": "A" * 5000,  # 5000 chars ~ 1250 tokens
                "metadata": {"source": "doc_large1.pdf"},
                "score": 0.9
            },
            {
                "content": "B" * 5000,
                "metadata": {"source": "doc_large2.pdf"},
                "score": 0.8
            },
            {
                "content": "C" * 2000,
                "metadata": {"source": "doc_medium.pdf"},
                "score": 0.7
            }
        ]
        
        # Test cu limit mic de tokens
        context = rag_system.intelligent_context_truncation(large_docs, max_tokens=2000)
        
        # Ar trebui să includă documentul cu scorul cel mai mare
        assert "doc_large1.pdf" in context
        
        # Ar trebui să respecte limita de tokens (aproximativ)
        estimated_tokens = len(context) // 4
        assert estimated_tokens <= 2500  # Allow some overhead

    @pytest.mark.asyncio
    async def test_error_handling_and_fallbacks(self, rag_system, mock_document_service):
        """Test gestionarea erorilor și fallback-uri."""
        
        # Test cu eroare în similarity search
        mock_document_service.similarity_search.side_effect = Exception("Connection error")
        
        result = await rag_system.enhance_prompt_with_context("Test query")
        
        assert result["has_context"] is False
        assert result["no_context_message"] is not None
        
        # Reset mock pentru test cu rezultate goale
        mock_document_service.similarity_search.side_effect = None
        mock_document_service.similarity_search.return_value = []
        
        result2 = await rag_system.enhance_prompt_with_context("Another test")
        
        assert result2["has_context"] is False
        assert result2["no_context_message"] is not None

    def test_performance_benchmarks(self, rag_system):
        """Test basic performance benchmarks pentru componentele cheie."""
        import time
        
        # Test query preprocessing speed
        start = time.time()
        for _ in range(100):
            rag_system.preprocess_query("Cum să predau eficient matematica?", "profesor")
        preprocess_time = time.time() - start
        
        assert preprocess_time < 1.0, f"Query preprocessing too slow: {preprocess_time:.3f}s for 100 queries"
        
        # Test query expansion speed
        start = time.time()
        for _ in range(100):
            rag_system.expand_query_with_synonyms("Profesorul motivează elevii în școală")
        expansion_time = time.time() - start
        
        assert expansion_time < 1.0, f"Query expansion too slow: {expansion_time:.3f}s for 100 queries"
        
        # Test keyword extraction speed
        start = time.time()
        for _ in range(100):
            rag_system.extract_keywords("Cum să dezvolt competențele pedagogice pentru motivarea elevilor?")
        keyword_time = time.time() - start
        
        assert keyword_time < 1.0, f"Keyword extraction too slow: {keyword_time:.3f}s for 100 queries"


def run_complete_system_test():
    """Rulează testele complete ale sistemului RAG."""
    print("🧪 Starting Complete RAG System Tests...")
    
    # Run pytest on this file
    exit_code = pytest.main([__file__, "-v", "--tb=short"])
    
    if exit_code == 0:
        print("✅ All RAG system tests passed!")
        print("\n📊 System Status:")
        print("• Phase 1 Features: ✅ Operational")
        print("• Phase 2 Features: ✅ Operational")
        print("• Query Preprocessing: ✅ Working")
        print("• Query Expansion: ✅ Working")
        print("• Hybrid Search: ✅ Working")
        print("• Intelligent Truncation: ✅ Working")
        print("• Conversation Context: ✅ Working")
        print("• Error Handling: ✅ Working")
    else:
        print("❌ Some tests failed. Check the output above.")
    
    return exit_code


if __name__ == "__main__":
    run_complete_system_test()
