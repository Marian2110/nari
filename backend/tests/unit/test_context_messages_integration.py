"""
Test pentru validarea că context_messages se folosesc corect în ChatOrchestrator și RAGService
"""

import pytest
from unittest.mock import Mock

from app.application.services.chat_orchestrator import ChatOrchestrator
from app.application.services.rag_service import RAGService


def test_rag_service_query_reformulation_with_context():
    """Test că RAGService reformulează query-ul folosind contextul conversației"""
    
    # Mock query service cu rezultate goale pentru prima încercare
    mock_query_service = Mock()
    mock_query_service.search_documents.return_value = []  # Nu găsește nimic prima dată
    
    rag_service = RAGService(mock_query_service)
    
    # Context messages simulează o conversație despre matematică
    context_messages = [
        {"role": "user", "content": "Care este diferența între adunare și înmulțire?"},
        {"role": "assistant", "content": "Adunarea este o operație matematică simplă..."},
        {"role": "user", "content": "Dă-mi exemple"}  # Query scurt care trebuie îmbunătățit
    ]
    
    # Call count pentru tracking
    call_count = [0]
    
    # Primul call returnează rezultate goale, al doilea cu query reformulat va găsi ceva
    def side_effect_search(*args, **kwargs):
        call_count[0] += 1
        # Primul apel (query original) - returnează gol
        if call_count[0] == 1:
            return []
        # Al doilea apel (query reformulat) - găsește rezultate
        return [
            {"content": "Exemple de adunare: 2+3=5", "score": 0.8, "source": "math.pdf"},
        ]
    
    mock_query_service.search_documents.side_effect = side_effect_search
    
    # Test reformularea
    result = rag_service.enhance_prompt_with_context(
        query="Dă-mi exemple", 
        persona="elev", 
        context_messages=context_messages
    )
    
    # Verifică că s-a încercat reformularea și s-au găsit rezultate
    assert mock_query_service.search_documents.call_count >= 2
    # Primul call pentru query original, al doilea pentru query reformulat


def test_rag_reformulate_query_with_context():
    """Test direct pentru metoda de reformulare a query-ului"""
    
    mock_query_service = Mock()
    rag_service = RAGService(mock_query_service)
    
    # Test 1: Query scurt cu context relevant
    context_messages = [
        {"role": "user", "content": "Explică-mi fotosinteza"},
        {"role": "assistant", "content": "Fotosinteza este un proces biologic..."},
        {"role": "user", "content": "Ce înseamnă?"}
    ]
    
    reformulated = rag_service._reformulate_query_with_context(
        "Ce înseamnă?", context_messages
    )
    
    # Query-ul ar trebui îmbunătățit cu context
    assert len(reformulated) > len("Ce înseamnă?")
    
    # Test 2: Query cu context despre materii
    context_with_subject = [
        {"role": "user", "content": "Vorbim despre matematică"},
        {"role": "assistant", "content": "Da, matematica este importantă"},
    ]
    
    reformulated_with_subject = rag_service._reformulate_query_with_context(
        "explică", context_with_subject
    )
    
    # Ar trebui să conțină "matematică"
    assert "matematică" in reformulated_with_subject.lower()


def test_chat_orchestrator_uses_context_messages():
    """Test că ChatOrchestrator folosește context_messages în conversație"""
    
    # Setup mock services
    lang_service = Mock()
    lang_service.detect_primary_language.return_value = "ro"
    
    translation_service = Mock()
    
    openai_service = Mock()
    # Mock streaming response
    async def mock_stream():
        yield "Răspuns"
        yield " bazat"
        yield " pe context"
    openai_service.instance_stream_chat_completion.return_value = mock_stream()
    
    personas_service = Mock()
    personas_service.get_system_prompt.return_value = "Ești un asistent educațional"
    personas_service.get_model_parameters.return_value = {
        "max_tokens": 150,
        "temperature": 0.7
    }
    
    rag_service = Mock()
    rag_service.enhance_prompt_with_context.return_value = {
        "has_context": True,
        "sources": [{"filename": "test.pdf", "content": "Context relevant"}],
        "context_data": {"context": "Context din documente"}
    }
    rag_service.format_enhanced_prompt.return_value = "System prompt îmbunătățit"
    
    # Creează orchestrator
    orchestrator = ChatOrchestrator(
        lang_service, translation_service, openai_service, 
        personas_service, rag_service
    )
    
    # Test că enhance_prompt_with_context este apelat cu context_messages
    context_messages = [
        {"role": "user", "content": "Întrebare anterioară"},
        {"role": "assistant", "content": "Răspuns anterior"}
    ]
    
    # Simulez apelul direct al metodei _simple_rag_processing
    result = orchestrator._simple_rag_processing(
        "Întrebare nouă", "elev", context_messages
    )
    
    # Verifică că RAG a fost apelat cu context_messages
    rag_service.enhance_prompt_with_context.assert_called_once_with(
        "Întrebare nouă", "elev", context_messages
    )
    
    # Verifică rezultatul
    assert result["has_context"] is True
    assert len(result["sources"]) > 0


if __name__ == "__main__":
    pytest.main([__file__])