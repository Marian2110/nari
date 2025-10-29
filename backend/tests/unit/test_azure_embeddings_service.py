import os
import sys
from unittest.mock import Mock, patch

import pytest

# Ensure backend root on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.infrastructure.llm.azure_embeddings import AzureOpenAIEmbeddingsCustom


@pytest.fixture
def mock_azure_client():
    """Fixture providing mocked AzureOpenAI client"""
    mock = Mock()
    return mock


@pytest.fixture
def embeddings_service(mock_azure_client):
    """Fixture providing AzureOpenAIEmbeddingsCustom with mocked client"""
    with patch('app.infrastructure.llm.azure_embeddings.AzureOpenAI', return_value=mock_azure_client):
        service = AzureOpenAIEmbeddingsCustom(
            deployment="test-embedding-deployment",
            endpoint="https://test.openai.azure.com/",
            api_key="test-key",
            api_version="2023-05-15",
            dimensions=1536
        )
        service.client = mock_azure_client  # Ensure mocked client is used
        return service


def test_init():
    """Test initialization of embeddings service"""
    with patch('app.infrastructure.llm.azure_embeddings.AzureOpenAI') as mock_azure:
        service = AzureOpenAIEmbeddingsCustom(
            deployment="test-deployment",
            endpoint="https://test.openai.azure.com/",
            api_key="test-key",
            api_version="2023-05-15",
            dimensions=1536
        )

        assert service.deployment == "test-deployment"
        assert service.dimensions == 1536
        mock_azure.assert_called_once()


def test_embed_query_success(embeddings_service, mock_azure_client):
    """Test embedding a single query successfully"""
    # Mock response
    mock_response = Mock()
    mock_response.data = [Mock(embedding=[0.1, 0.2, 0.3])]
    mock_azure_client.embeddings.create.return_value = mock_response

    result = embeddings_service.embed_query("Test query")

    assert result == [0.1, 0.2, 0.3]
    mock_azure_client.embeddings.create.assert_called_once_with(
        input=["Test query"],
        model="test-embedding-deployment"
    )


def test_embed_query_error(embeddings_service, mock_azure_client):
    """Test embed_query handles errors"""
    mock_azure_client.embeddings.create.side_effect = Exception("API Error")

    with pytest.raises(Exception, match="API Error"):
        embeddings_service.embed_query("Test query")


def test_embed_documents_success(embeddings_service, mock_azure_client):
    """Test embedding multiple documents successfully"""
    # Mock response
    mock_response = Mock()
    mock_response.data = [
        Mock(embedding=[0.1, 0.2]),
        Mock(embedding=[0.3, 0.4]),
        Mock(embedding=[0.5, 0.6])
    ]
    mock_azure_client.embeddings.create.return_value = mock_response

    texts = ["Doc 1", "Doc 2", "Doc 3"]

    with patch('time.sleep'):  # Mock sleep to speed up test
        result = embeddings_service.embed_documents(texts)

    assert len(result) == 3
    assert result[0] == [0.1, 0.2]
    assert result[1] == [0.3, 0.4]
    assert result[2] == [0.5, 0.6]
    mock_azure_client.embeddings.create.assert_called_once()


def test_embed_documents_empty_texts(embeddings_service, mock_azure_client):
    """Test embedding empty text list"""
    result = embeddings_service.embed_documents([])

    assert result == []
    mock_azure_client.embeddings.create.assert_not_called()


def test_embed_documents_filters_empty_strings(embeddings_service, mock_azure_client):
    """Test that empty or whitespace-only texts are filtered"""
    mock_response = Mock()
    mock_response.data = [
        Mock(embedding=[0.1, 0.2]),
        Mock(embedding=[0.3, 0.4])
    ]
    mock_azure_client.embeddings.create.return_value = mock_response

    texts = ["Valid text 1", "", "  ", "Valid text 2", None]

    with patch('time.sleep'):
        result = embeddings_service.embed_documents(texts)

    # Should only embed 2 valid texts
    assert len(result) == 2
    call_args = mock_azure_client.embeddings.create.call_args
    assert call_args.kwargs['input'] == ["Valid text 1", "Valid text 2"]


def test_embed_documents_batching(embeddings_service, mock_azure_client):
    """Test that large document lists are batched"""

    # Mock multiple batch responses
    def create_batch_response(*args, **kwargs):
        batch_size = len(kwargs['input'])
        return Mock(data=[Mock(embedding=[0.1] * batch_size) for _ in range(batch_size)])

    mock_azure_client.embeddings.create.side_effect = create_batch_response

    # Create 250 texts (should require 3 batches with batch_size=100)
    texts = [f"Document {i}" for i in range(250)]

    with patch('time.sleep'):  # Mock sleep to speed up test
        result = embeddings_service.embed_documents(texts)

    assert len(result) == 250
    # Should be called 3 times (100, 100, 50)
    assert mock_azure_client.embeddings.create.call_count == 3


def test_embed_documents_rate_limit_retry(embeddings_service, mock_azure_client):
    """Test retry logic on rate limit error"""
    # First call raises 429, second succeeds
    mock_response = Mock()
    mock_response.data = [Mock(embedding=[0.1, 0.2])]

    mock_azure_client.embeddings.create.side_effect = [
        Exception("429 rate limit exceeded"),
        mock_response
    ]

    texts = ["Test doc"]

    with patch('time.sleep'):  # Mock sleep to speed up test
        result = embeddings_service.embed_documents(texts)

    assert len(result) == 1
    assert result[0] == [0.1, 0.2]
    # Should be called twice (once fail, once succeed)
    assert mock_azure_client.embeddings.create.call_count == 2


def test_embed_documents_rate_limit_keyword_retry(embeddings_service, mock_azure_client):
    """Test retry on rate limit with 'rate' keyword in error"""
    mock_response = Mock()
    mock_response.data = [Mock(embedding=[0.1, 0.2])]

    mock_azure_client.embeddings.create.side_effect = [
        Exception("Rate limit error occurred"),
        mock_response
    ]

    texts = ["Test doc"]

    with patch('time.sleep'):
        result = embeddings_service.embed_documents(texts)

    assert len(result) == 1
    assert mock_azure_client.embeddings.create.call_count == 2


def test_embed_documents_non_rate_limit_error_raises(embeddings_service, mock_azure_client):
    """Test that non-rate-limit errors are raised"""
    mock_azure_client.embeddings.create.side_effect = Exception("Server error")

    texts = ["Test doc"]

    with patch('time.sleep'):
        with pytest.raises(Exception, match="Server error"):
            embeddings_service.embed_documents(texts)


def test_embed_documents_batch_delay(embeddings_service, mock_azure_client):
    """Test that delay is applied between batches"""
    mock_response = Mock()
    mock_response.data = [Mock(embedding=[0.1] * 100)]
    mock_azure_client.embeddings.create.return_value = mock_response

    # Create 150 texts (2 batches)
    texts = [f"Document {i}" for i in range(150)]

    with patch('time.sleep') as mock_sleep:
        embeddings_service.embed_documents(texts)

        # Should sleep once between batches (delay_between_batches = 5.0)
        assert mock_sleep.call_count >= 1
        mock_sleep.assert_any_call(5.0)


def test_embed_documents_strips_whitespace(embeddings_service, mock_azure_client):
    """Test that texts are stripped of leading/trailing whitespace"""
    mock_response = Mock()
    mock_response.data = [Mock(embedding=[0.1, 0.2])]
    mock_azure_client.embeddings.create.return_value = mock_response

    texts = ["  Text with spaces  ", "\tTabbed text\n"]

    with patch('time.sleep'):
        embeddings_service.embed_documents(texts)

    call_args = mock_azure_client.embeddings.create.call_args
    assert call_args.kwargs['input'] == ["Text with spaces", "Tabbed text"]


def test_embed_documents_all_invalid_texts(embeddings_service, mock_azure_client):
    """Test embedding with all invalid texts"""
    texts = ["", "  ", None, "\t\n"]

    result = embeddings_service.embed_documents(texts)

    assert result == []
    mock_azure_client.embeddings.create.assert_not_called()
