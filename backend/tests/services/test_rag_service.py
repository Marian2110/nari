import pytest
from unittest.mock import MagicMock, AsyncMock

from app.services.document_service import DocumentProcessingService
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
    assert "doc1.pdf" in result["sources"]
    assert "doc2.pdf" in result["sources"]
    assert "Un algoritm este o secvență de pași." in result["context"]
    mock_document_service.similarity_search.assert_called_once_with(query, k=5)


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
        {"content": "Acest document are un scor prea mic.", "metadata": {"source": "doc_low_score.pdf"}, "score": 0.5},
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
        "sources": ["doc1.pdf"]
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
