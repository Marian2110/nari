"""
Teste avansate pentru RAGService - Phase 2 Features
Testează Query Expansion, Hybrid Search, Advanced Processing
"""
from unittest.mock import MagicMock, patch
import pytest

from app.services.document_processing_service import DocumentProcessingService
from app.services.rag_service import RAGService


@pytest.fixture
def mock_document_service():
    """Fixture for a mocked DocumentProcessingService."""
    service = MagicMock(spec=DocumentProcessingService)
    service.similarity_search = MagicMock()
    return service


@pytest.fixture
def advanced_rag_service(mock_document_service):
    """Fixture for RAGService with advanced Phase 2 capabilities."""
    return RAGService(document_service=mock_document_service)


class TestQueryPreprocessing:
    """Test suite pentru Query Preprocessing functionality."""

    def test_preprocess_query_with_educational_pattern(self, advanced_rag_service):
        """Test query enhancement cu educational patterns."""
        query = "Ce este matematica?"
        persona = "elev"
        
        result = advanced_rag_service.preprocess_query(query, persona)
        
        # Should enhance with pattern "ce este" -> "definiție concept explicare"
        expected_enhancement = "definiție concept explicare"
        assert expected_enhancement in result
        assert "Ce este matematica?" in result
        assert result != query  # Query should be enhanced

    def test_preprocess_query_with_persona_context(self, advanced_rag_service):
        """Test persona-specific context addition."""
        query = "Cum să predau eficient?"
        persona = "profesor"
        
        result = advanced_rag_service.preprocess_query(query, persona)
        
        # Should add professor-specific context
        expected_persona_context = "metodologie pedagogică resurse didactice strategii predare"
        assert expected_persona_context in result

    def test_preprocess_query_no_pattern_match(self, advanced_rag_service):
        """Test query preprocessing când nu există pattern matches."""
        query = "Salut, cum te cheamă?"
        persona = "elev"
        
        result = advanced_rag_service.preprocess_query(query, persona)
        
        # Should still add persona context even without educational patterns
        assert query.lower() in result  # Original query should be in result
        assert "explicație simplă" in result  # Persona context should be added

    @pytest.mark.parametrize("query,expected_enhancement", [
        ("Cum să învăț mai bine?", "proces metodă procedură ghid"),
        ("Ce este importantă educația?", "definiție concept explicare"),  # "ce este" has priority over "de ce"
        ("Care sunt avantajele?", "listă enumerare exemple"),
        ("Când să studiez?", "timp perioadă moment"),
    ])
    def test_preprocess_query_various_patterns(self, advanced_rag_service, query, expected_enhancement):
        """Test multiple educational patterns."""
        result = advanced_rag_service.preprocess_query(query, "elev")
        
        assert expected_enhancement in result
        assert query in result


class TestQueryExpansion:
    """Test suite pentru Query Expansion with Synonyms."""

    def test_expand_query_with_educational_synonyms(self, advanced_rag_service):
        """Test query expansion cu sinonime educaționale."""
        query = "Profesorul vorbește cu elevii"
        
        result = advanced_rag_service.expand_query_with_synonyms(query)
        
        # Should expand "profesor" and "elevi" with synonyms
        assert "studenți" in result or "cursanți" in result  # elevi synonyms
        assert "cadru didactic" in result or "educator" in result  # profesor synonyms
        assert query in result  # Original query should remain

    def test_expand_query_with_contextual_terms(self, advanced_rag_service):
        """Test expansion cu contextual terms."""
        query = "Cum să creez un climat prietenos?"
        
        result = advanced_rag_service.expand_query_with_synonyms(query)
        
        # Should expand "climat" and "prietenos" with contextual terms
        assert "atmosferă" in result or "mediu" in result  # climat contexts
        assert "pozitiv" in result or "plăcut" in result  # prietenos contexts

    def test_expand_query_no_expansion(self, advanced_rag_service):
        """Test query expansion când nu există termeni de expandat."""
        query = "Întrebare fără termeni cunoscuți"
        
        result = advanced_rag_service.expand_query_with_synonyms(query)
        
        # Should return original query when no expansion terms found
        assert result == query

    def test_expand_query_max_expansions_limit(self, advanced_rag_service):
        """Test limitarea numărului de expansiuni."""
        query = "elevi"
        max_expansions = 1
        
        result = advanced_rag_service.expand_query_with_synonyms(query, max_expansions)
        
        # Should limit to max_expansions synonyms
        synonyms_count = len([word for word in result.split() if word in ["studenți", "cursanți", "școlarați", "copii", "tineri"]])
        assert synonyms_count <= max_expansions


class TestKeywordExtraction:
    """Test suite pentru Keyword Extraction."""

    def test_extract_keywords_basic(self, advanced_rag_service):
        """Test basic keyword extraction."""
        query = "Cum să predau matematica elevilor de liceu?"
        
        keywords = advanced_rag_service.extract_keywords(query)
        
        # Should extract meaningful keywords, excluding stopwords
        expected_keywords = ["predau", "matematica", "elevilor", "liceu"]
        for keyword in expected_keywords:
            assert keyword in keywords
        
        # Should exclude Romanian stopwords
        stopwords = ["cum", "să", "de"]
        for stopword in stopwords:
            assert stopword not in keywords

    def test_extract_keywords_min_length(self, advanced_rag_service):
        """Test keyword extraction cu minimum length filter."""
        query = "Ce și cum să fac în școală?"
        min_length = 4
        
        keywords = advanced_rag_service.extract_keywords(query, min_length)
        
        # Should only include words >= min_length
        for keyword in keywords:
            assert len(keyword) >= min_length

    def test_extract_keywords_empty_query(self, advanced_rag_service):
        """Test keyword extraction cu query gol."""
        query = ""
        
        keywords = advanced_rag_service.extract_keywords(query)
        
        assert keywords == []


class TestHybridSearch:
    """Test suite pentru Hybrid Search functionality."""

    def test_hybrid_search_basic_combination(self, advanced_rag_service):
        """Test basic hybrid search combination."""
        vector_results = [
            {"content": "Content 1", "metadata": {"source": "doc1.pdf"}, "score": 0.8}
        ]
        keyword_results = [
            {"content": "Content 1", "metadata": {"source": "doc1.pdf"}, "keyword_score": 0.9}
        ]
        
        hybrid_results = advanced_rag_service.hybrid_search(vector_results, keyword_results, alpha=0.7)
        
        assert len(hybrid_results) == 1
        result = hybrid_results[0]
        
        # Should have combined score: 0.7 * 0.8 + 0.3 * 0.9 = 0.83
        expected_score = 0.7 * 0.8 + 0.3 * 0.9
        assert abs(result["score"] - expected_score) < 0.01
        assert "vector_score" in result
        assert "keyword_score" in result

    def test_hybrid_search_vector_only_docs(self, advanced_rag_service):
        """Test hybrid search cu documente doar în vector results."""
        vector_results = [
            {"content": "Vector only content", "metadata": {"source": "doc1.pdf"}, "score": 0.8}
        ]
        keyword_results = []
        
        hybrid_results = advanced_rag_service.hybrid_search(vector_results, keyword_results, alpha=0.7)
        
        assert len(hybrid_results) == 1
        result = hybrid_results[0]
        
        # Should use vector score with 0 keyword score
        expected_score = 0.7 * 0.8 + 0.3 * 0.0
        assert abs(result["score"] - expected_score) < 0.01

    def test_hybrid_search_keyword_only_docs(self, advanced_rag_service):
        """Test hybrid search cu documente doar în keyword results."""
        vector_results = []
        keyword_results = [
            {"content": "Keyword only content", "metadata": {"source": "doc2.pdf"}, "keyword_score": 0.9}
        ]
        
        hybrid_results = advanced_rag_service.hybrid_search(vector_results, keyword_results, alpha=0.7)
        
        assert len(hybrid_results) == 1
        result = hybrid_results[0]
        
        # Should use keyword score with default vector score (0.3)
        expected_score = 0.7 * 0.3 + 0.3 * 0.9
        assert abs(result["score"] - expected_score) < 0.01

    def test_hybrid_search_sorting(self, advanced_rag_service):
        """Test că hybrid search sortează rezultatele descendent după scor."""
        vector_results = [
            {"content": "Content 1", "metadata": {"source": "doc1.pdf"}, "score": 0.6},
            {"content": "Content 2", "metadata": {"source": "doc2.pdf"}, "score": 0.9}
        ]
        keyword_results = [
            {"content": "Content 1", "metadata": {"source": "doc1.pdf"}, "keyword_score": 0.8},
            {"content": "Content 2", "metadata": {"source": "doc2.pdf"}, "keyword_score": 0.3}
        ]
        
        hybrid_results = advanced_rag_service.hybrid_search(vector_results, keyword_results, alpha=0.7)
        
        assert len(hybrid_results) == 2
        # Results should be sorted by hybrid score descending
        assert hybrid_results[0]["score"] >= hybrid_results[1]["score"]


class TestAdvancedQueryProcessing:
    """Test suite pentru Advanced Query Processing pipeline."""

    @pytest.mark.asyncio
    async def test_advanced_query_processing_full_pipeline(self, advanced_rag_service, mock_document_service):
        """Test complete advanced query processing pipeline."""
        query = "Cum pot să motivez elevii în climat prietenos?"
        persona = "profesor"
        
        # Mock vector search results
        mock_document_service.similarity_search.return_value = [
            {"content": "Motivarea elevilor este crucială pentru un climat pozitiv în clasă.", 
             "metadata": {"source": "motivatie_elevi.pdf"}, "score": 0.75},
            {"content": "Strategii pentru crearea unui mediu de învățare plăcut.",
             "metadata": {"source": "mediu_invatare.pdf"}, "score": 0.68}
        ]
        
        result = await advanced_rag_service.advanced_query_processing(query, persona, use_hybrid=True)
        
        # Should return processed results with metadata
        assert "results" in result
        assert "method" in result
        assert "original_query" in result
        assert "enhanced_query" in result
        assert "expanded_query" in result
        assert "keywords" in result
        
        assert result["original_query"] == query
        assert len(result["results"]) >= 1
        assert result["method"] in ["hybrid", "vector_fallback"]

    @pytest.mark.asyncio
    async def test_advanced_query_processing_vector_only(self, advanced_rag_service, mock_document_service):
        """Test advanced processing cu vector-only mode."""
        query = "Ce este un algoritm?"
        persona = "elev"
        
        mock_document_service.similarity_search.return_value = [
            {"content": "Un algoritm este o secvență de pași.", 
             "metadata": {"source": "algoritmi.pdf"}, "score": 0.8}
        ]
        
        result = await advanced_rag_service.advanced_query_processing(query, persona, use_hybrid=False)
        
        assert result["method"] == "vector_only"
        assert "keywords" not in result  # Keywords not extracted in vector-only mode
        assert len(result["results"]) == 1

    @pytest.mark.asyncio
    async def test_advanced_query_processing_no_results(self, advanced_rag_service, mock_document_service):
        """Test advanced processing când nu există rezultate."""
        query = "Întrebare fără răspuns"
        persona = "elev"
        
        mock_document_service.similarity_search.return_value = []
        
        result = await advanced_rag_service.advanced_query_processing(query, persona)
        
        assert result["results"] == []
        assert result["method"] == "vector_fallback"
        assert result["vector_count"] == 0


class TestIntelligentContextTruncation:
    """Test suite pentru Intelligent Context Truncation."""

    def test_intelligent_context_truncation_basic(self, advanced_rag_service):
        """Test basic context truncation functionality."""
        filtered_docs = [
            {"content": "A" * 2000, "metadata": {"source": "doc1.pdf"}, "score": 0.9},
            {"content": "B" * 2000, "metadata": {"source": "doc2.pdf"}, "score": 0.8}
        ]
        max_tokens = 1000
        
        context = advanced_rag_service.intelligent_context_truncation(filtered_docs, max_tokens)
        
        # Should build context within token limit
        estimated_tokens = len(context) // 4  # Rough estimation
        assert estimated_tokens <= max_tokens + 200  # Allow some overhead for headers
        
        # Should prioritize higher-scored documents
        assert "doc1.pdf" in context  # Higher score should be included first

    def test_intelligent_context_truncation_sorting(self, advanced_rag_service):
        """Test că documentele sunt sortate după scor."""
        filtered_docs = [
            {"content": "Low score content", "metadata": {"source": "doc_low.pdf"}, "score": 0.5},
            {"content": "High score content", "metadata": {"source": "doc_high.pdf"}, "score": 0.9},
            {"content": "Medium score content", "metadata": {"source": "doc_med.pdf"}, "score": 0.7}
        ]
        
        context = advanced_rag_service.intelligent_context_truncation(filtered_docs, 5000)
        
        # Higher score document should appear first
        high_pos = context.find("doc_high.pdf")
        med_pos = context.find("doc_med.pdf")
        low_pos = context.find("doc_low.pdf")
        
        assert high_pos < med_pos < low_pos

    def test_intelligent_context_truncation_empty_input(self, advanced_rag_service):
        """Test truncation cu input gol."""
        filtered_docs = []
        
        context = advanced_rag_service.intelligent_context_truncation(filtered_docs, 3000)
        
        assert context == ""


class TestIntegrationPhase2:
    """Integration tests pentru toate funcționalitățile Phase 2."""

    @pytest.mark.asyncio
    async def test_full_rag_pipeline_with_phase2_features(self, advanced_rag_service, mock_document_service):
        """Test complete RAG pipeline cu toate funcționalitățile Phase 2."""
        query = "Cum să construiesc relații cu elevii pentru un climat pozitiv?"
        persona = "profesor"
        
        # Mock realistic document results
        mock_document_service.similarity_search.return_value = [
            {"content": "Construirea relațiilor cu studenții necesită empatie și înțelegere. " +
                       "Un mediu prietenos se bazează pe comunicarea deschisă.",
             "metadata": {"source": "relatii_profesor_elev.pdf"}, "score": 0.72},
            {"content": "Strategii pentru motivarea cursanților în contextul educațional modern. " +
                       "Atmosfera pozitivă influențează performanța academică.",
             "metadata": {"source": "motivare_educationala.pdf"}, "score": 0.68},
            {"content": "Tehnici pedagogice pentru dezvoltarea unui cadru de învățare colaborativ.",
             "metadata": {"source": "pedagogie_moderna.pdf"}, "score": 0.65}
        ]
        
        # Test complete pipeline
        result = await advanced_rag_service.enhance_prompt_with_context(query, persona)
        
        # Should successfully process with advanced features
        assert result["has_context"] is True
        assert len(result["sources"]) >= 1
        assert result["context"] is not None
        assert len(result["context"]) > 0
        
        # Verify that enhanced processing was used
        mock_document_service.similarity_search.assert_called_once()
        
        # The search query should be enhanced compared to original
        call_args = mock_document_service.similarity_search.call_args
        search_query = call_args[0][0]  # First positional argument
        
        # Should contain enhanced elements (from preprocessing, expansion, etc.)
        # Note: exact content depends on which enhancements apply
        assert len(search_query) >= len(query)  # Should be enhanced or same length

    @pytest.mark.asyncio 
    async def test_conversation_context_with_phase2_enhancements(self, advanced_rag_service, mock_document_service):
        """Test conversation context cu Phase 2 enhancements."""
        query = "Cum să motivez mai bine elevii?"
        conversation_messages = [
            {"role": "user", "content": "Ce stratégii pentru relații pozitive cu studenții?"},
            {"role": "assistant", "content": "Pentru relații pozitive cu studenții..."},
            {"role": "user", "content": query}
        ]
        previous_sources = [{"filename": "relatii_elevi.pdf", "content": "Previous content"}]
        
        # Mock no direct results but allow relaxed threshold  
        mock_document_service.similarity_search.return_value = [
            {"content": "Motivarea cursanților prin tehnici interactive.",
             "metadata": {"source": "motivare_interactiva.pdf"}, "score": 0.35}  # Below main threshold, above follow-up
        ]
        
        result = await advanced_rag_service.enhance_prompt_with_conversation_context(
            query, conversation_messages, previous_sources, persona="profesor"
        )
        
        # Should handle follow-up with enhanced processing
        # Exact behavior depends on threshold and relaxed context logic
        assert "has_context" in result
        assert "allow_conversation" in result or result["has_context"]


if __name__ == "__main__":
    pytest.main([__file__])
