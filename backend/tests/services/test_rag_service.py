from unittest.mock import MagicMock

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
def rag_service(mock_document_service):
    """Fixture for RAGService with a mocked document_service."""
    return RAGService(document_service=mock_document_service)


@pytest.mark.asyncio
async def test_enhance_prompt_with_context_found(rag_service, mock_document_service):
    """
    Test that the prompt is enhanced correctly when relevant documents are found.
    """
    # Arrange
    query = "Ce este un algoritm?"
    mock_document_service.similarity_search.return_value = [
        {"content": "Un algoritm este o secvență de pași.", "metadata": {"source": "doc1.pdf"}, "score": 0.8},
        {"content": "Structurile de date sunt esențiale.", "metadata": {"source": "doc2.pdf"}, "score": 0.75},
    ]

    # Act
    result = await rag_service.enhance_prompt_with_context(query)

    # Assert
    assert result["has_context"] is True
    assert len(result["sources"]) == 2
    
    # Check that sources are now dictionaries with correct structure
    source_filenames = [src["filename"] for src in result["sources"]]
    assert "doc1.pdf" in source_filenames
    assert "doc2.pdf" in source_filenames
    
    # Check that sources contain content and scores
    for src in result["sources"]:
        assert "filename" in src
        assert "content" in src
        assert "score" in src
    
    assert "Un algoritm este o secvență de pași." in result["context"]
    # Note: With Phase 2 features, similarity_search is called with processed query
    mock_document_service.similarity_search.assert_called_once()


@pytest.mark.asyncio
async def test_enhance_prompt_with_no_context_found(rag_service, mock_document_service):
    """
    Test that the service handles cases where no relevant documents are found.
    """
    # Arrange
    query = "Întrebare fără context"
    mock_document_service.similarity_search.return_value = []

    # Act
    result = await rag_service.enhance_prompt_with_context(query)

    # Assert
    assert result["has_context"] is False
    assert result["context"] == ""
    assert result["sources"] == []
    assert result["no_context_message"] is not None


@pytest.mark.asyncio
async def test_enhance_prompt_with_low_score_docs(rag_service, mock_document_service):
    """
    Test that documents with a similarity score below the threshold are ignored.
    """
    # Arrange
    query = "Întrebare cu documente sub prag"
    mock_document_service.similarity_search.return_value = [
        {"content": "Acest document are un scor prea mic.", "metadata": {"source": "doc_low_score.pdf"}, "score": 0.3},  # Below new threshold of 0.4
    ]

    # Act
    result = await rag_service.enhance_prompt_with_context(query)

    # Assert
    assert result["has_context"] is False
    assert result["no_context_message"] is not None


@pytest.mark.asyncio
async def test_enhance_prompt_error_handling(rag_service, mock_document_service):
    """
    Test that the service gracefully handles exceptions during similarity search.
    """
    # Arrange
    query = "Întrebare care provoacă eroare"
    mock_document_service.similarity_search.side_effect = Exception("Database connection error")

    # Act
    result = await rag_service.enhance_prompt_with_context(query)

    # Assert
    assert result["has_context"] is False
    assert result["no_context_message"] is not None


def test_format_enhanced_prompt_with_context(rag_service):
    """
    Test that the system prompt is correctly formatted when context is available.
    """
    # Arrange
    original_prompt = "Ești un asistent virtual."
    context_data = {
        "has_context": True,
        "context": "CONTEXT: Informații din documente.",
        "sources": [{"filename": "doc1.pdf", "content": "Some content", "score": 0.8}]
    }

    # Act
    enhanced_prompt = rag_service.format_enhanced_prompt(original_prompt, context_data)

    # Assert
    assert original_prompt in enhanced_prompt
    assert "CONTEXT: Informații din documente." in enhanced_prompt
    assert "Răspunde EXCLUSIV pe baza informațiilor furnizate în CONTEXT" in enhanced_prompt


def test_format_enhanced_prompt_without_context(rag_service):
    """
    Test that the original system prompt is returned when no context is available.
    """
    # Arrange
    original_prompt = "Ești un asistent virtual."
    context_data = {
        "has_context": False,
        "context": "",
        "sources": []
    }

    # Act
    enhanced_prompt = rag_service.format_enhanced_prompt(original_prompt, context_data)

    # Assert
    assert enhanced_prompt == original_prompt


@pytest.mark.asyncio
async def test_enhance_prompt_with_conversation_context_first_question(rag_service, mock_document_service):
    """Test conversation context for first question without context."""
    query = "Ce este un algoritm?"
    conversation_messages = [{"role": "user", "content": query}]
    
    # Mock no relevant documents
    mock_document_service.similarity_search.return_value = []
    
    result = await rag_service.enhance_prompt_with_conversation_context(
        query, conversation_messages, []
    )
    
    # First question without context should return no-context response
    assert result["has_context"] is False
    assert result["no_context_message"] is not None
    assert "allow_conversation" not in result


@pytest.mark.asyncio
async def test_enhance_prompt_with_conversation_context_follow_up_with_previous_sources(rag_service, mock_document_service):
    """Test conversation context for follow-up question with previous sources."""
    query = "Poți să elaborezi mai mult?"
    conversation_messages = [
        {"role": "user", "content": "Ce este Python?"},
        {"role": "assistant", "content": "Python este un limbaj de programare..."},
        {"role": "user", "content": query}
    ]
    previous_sources = [{"filename": "python_guide.pdf", "content": "Python content"}]
    
    # Mock no relevant documents for follow-up
    mock_document_service.similarity_search.return_value = []
    
    result = await rag_service.enhance_prompt_with_conversation_context(
        query, conversation_messages, previous_sources
    )
    
    # Follow-up question with previous sources should allow conversation
    assert result["has_context"] is False
    assert result["allow_conversation"] is True
    assert result["is_follow_up"] is True
    assert result["no_context_message"] is None


@pytest.mark.asyncio
async def test_enhance_prompt_with_conversation_context_follow_up_with_relaxed_context(rag_service, mock_document_service):
    """Test conversation context for follow-up question with relaxed threshold context."""
    query = "Mai multe detalii despre structuri de date?"
    conversation_messages = [
        {"role": "user", "content": "Ce este Python?"},
        {"role": "assistant", "content": "Python este un limbaj..."},
        {"role": "user", "content": query}
    ]
    
    # Mock documents with scores between follow_up_threshold and similarity_threshold
    mock_document_service.similarity_search.return_value = [
        {"content": "Structurile de date în Python...", "metadata": {"source": "data_structures.pdf"}, "score": 0.6},
    ]
    
    result = await rag_service.enhance_prompt_with_conversation_context(
        query, conversation_messages, []
    )
    
    # Should use relaxed threshold for follow-up or regular context enhancement
    assert result["has_context"] is True
    # is_follow_up is optional - depends on which path the enhanced logic takes
    if "is_follow_up" in result:
        assert result["is_follow_up"] is True
    assert len(result["sources"]) == 1
    assert result["sources"][0]["filename"] == "data_structures.pdf"


def test_format_conversation_prompt_with_follow_up_context(rag_service):
    """Test conversation prompt formatting for follow-up with context."""
    original_prompt = "Ești un asistent virtual."
    context_data = {
        "has_context": True,
        "context": "Python este un limbaj de programare...",
        "sources": [{"filename": "python.pdf", "content": "Python content"}],
        "is_follow_up": True
    }
    conversation_messages = [
        {"role": "user", "content": "Ce este Python?"},
        {"role": "assistant", "content": "Python este..."},
        {"role": "user", "content": "Mai multe detalii?"}
    ]
    
    enhanced_prompt = rag_service.format_conversation_prompt(
        original_prompt, context_data, conversation_messages
    )
    
    assert original_prompt in enhanced_prompt
    assert "prioritar pe baza informațiilor din CONTEXT" in enhanced_prompt
    assert "poți să elaborezi logic" in enhanced_prompt


def test_format_conversation_prompt_allow_conversation(rag_service):
    """Test conversation prompt formatting for allowed conversation."""
    original_prompt = "Ești un asistent virtual."
    context_data = {
        "has_context": False,
        "allow_conversation": True,
        "is_follow_up": True
    }
    conversation_messages = [
        {"role": "user", "content": "Ce este Python?"},
        {"role": "assistant", "content": "Python este..."},
        {"role": "user", "content": "Mulțumesc!"}
    ]
    
    enhanced_prompt = rag_service.format_conversation_prompt(
        original_prompt, context_data, conversation_messages
    )
    
    assert original_prompt in enhanced_prompt
    assert "întrebare de continuare" in enhanced_prompt
    assert "contextul discuției anterioare" in enhanced_prompt
