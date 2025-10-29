import os
import sys
from unittest.mock import Mock, patch

import pytest

# Ensure backend root on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.llm.openai_service import OpenAIService
from app.application.interfaces.llm_interfaces import ChatMessage, ChatCompletionChunk


@pytest.fixture
def mock_llm_service():
    """Fixture providing mocked LLM service"""
    mock = Mock()
    mock.__class__.__name__ = "MockLLMService"
    mock.get_model_info = Mock(return_value={"model": "test-model", "version": "1.0"})
    return mock


@pytest.fixture
def openai_service(mock_llm_service):
    """Fixture providing OpenAIService with mocked LLM service"""
    return OpenAIService(llm_service=mock_llm_service)


def test_init_with_custom_service(mock_llm_service):
    """Test initialization with custom LLM service"""
    service = OpenAIService(llm_service=mock_llm_service)
    assert service._llm_service == mock_llm_service


def test_init_with_default_service():
    """Test initialization with default AzureOpenAILLMService"""
    with patch('app.application.services.llm.openai_service.AzureOpenAILLMService') as mock_azure:
        service = OpenAIService()
        mock_azure.assert_called_once()
        assert service._llm_service is not None


@pytest.mark.asyncio
async def test_instance_stream_chat_completion_success(openai_service, mock_llm_service):
    """Test streaming chat completion with valid messages"""

    # Mock streaming response
    async def mock_stream(request):
        yield ChatCompletionChunk(content="Hello ")
        yield ChatCompletionChunk(content="world")
        yield ChatCompletionChunk(content="!")

    mock_llm_service.stream_chat_completion = Mock(side_effect=mock_stream)

    messages = [
        {"role": "user", "content": "Hi"},
        {"role": "assistant", "content": "Hello"}
    ]

    chunks = []
    async for chunk in openai_service.instance_stream_chat_completion(
            messages=messages,
            max_tokens=100,
            temperature=0.7
    ):
        chunks.append(chunk)

    assert chunks == ["Hello ", "world", "!"]
    mock_llm_service.stream_chat_completion.assert_called_once()


@pytest.mark.asyncio
async def test_instance_stream_chat_completion_with_dict_messages(openai_service, mock_llm_service):
    """Test that dict messages are converted to ChatMessage objects"""

    async def mock_stream(request):
        # Verify request has ChatMessage objects
        assert all(isinstance(msg, ChatMessage) for msg in request.messages)
        assert request.messages[0].role == "user"
        assert request.messages[0].content == "Test message"
        yield ChatCompletionChunk(content="Response")

    mock_llm_service.stream_chat_completion = Mock(side_effect=mock_stream)

    messages = [{"role": "user", "content": "Test message"}]

    chunks = []
    async for chunk in openai_service.instance_stream_chat_completion(
            messages=messages,
            max_tokens=50,
            temperature=0.5
    ):
        chunks.append(chunk)

    assert chunks == ["Response"]


@pytest.mark.asyncio
async def test_instance_stream_chat_completion_skips_invalid_messages(openai_service, mock_llm_service):
    """Test that invalid message formats are skipped"""

    async def mock_stream(request):
        # Should only have valid messages
        assert len(request.messages) == 1
        assert request.messages[0].content == "Valid message"
        yield ChatCompletionChunk(content="OK")

    mock_llm_service.stream_chat_completion = Mock(side_effect=mock_stream)

    messages = [
        {"role": "user", "content": "Valid message"},
        "invalid string message",  # Should be skipped
        123,  # Should be skipped
    ]

    chunks = []
    async for chunk in openai_service.instance_stream_chat_completion(
            messages=messages,
            max_tokens=50,
            temperature=0.5
    ):
        chunks.append(chunk)

    assert chunks == ["OK"]


@pytest.mark.asyncio
async def test_instance_stream_chat_completion_error_handling(openai_service, mock_llm_service):
    """Test error handling in streaming"""

    async def mock_stream_error(request):
        raise Exception("API Error")
        yield  # Make it a generator

    mock_llm_service.stream_chat_completion = Mock(side_effect=mock_stream_error)

    messages = [{"role": "user", "content": "Test"}]

    with pytest.raises(Exception, match="API Error"):
        async for chunk in openai_service.instance_stream_chat_completion(
                messages=messages,
                max_tokens=50,
                temperature=0.5
        ):
            pass


@pytest.mark.asyncio
async def test_instance_stream_chat_completion_request_parameters(openai_service, mock_llm_service):
    """Test that request parameters are correctly passed"""

    async def mock_stream(request):
        assert request.max_tokens == 200
        assert request.temperature == 0.8
        assert request.stream is True
        yield ChatCompletionChunk(content="Test")

    mock_llm_service.stream_chat_completion = Mock(side_effect=mock_stream)

    messages = [{"role": "user", "content": "Test"}]

    async for chunk in openai_service.instance_stream_chat_completion(
            messages=messages,
            max_tokens=200,
            temperature=0.8
    ):
        pass


def test_get_service_info(openai_service, mock_llm_service):
    """Test getting service information"""
    info = openai_service.get_service_info()

    assert info["adapter_class"] == "OpenAIService"
    assert info["underlying_service"] == "MockLLMService"
    assert info["service_info"] == {"model": "test-model", "version": "1.0"}
    assert info["compatibility_mode"] is True

    mock_llm_service.get_model_info.assert_called_once()


@pytest.mark.asyncio
async def test_instance_stream_with_empty_messages(openai_service, mock_llm_service):
    """Test streaming with empty messages list"""

    async def mock_stream(request):
        assert len(request.messages) == 0
        yield ChatCompletionChunk(content="Empty")

    mock_llm_service.stream_chat_completion = Mock(side_effect=mock_stream)

    messages = []

    chunks = []
    async for chunk in openai_service.instance_stream_chat_completion(
            messages=messages,
            max_tokens=50,
            temperature=0.5
    ):
        chunks.append(chunk)

    assert chunks == ["Empty"]


@pytest.mark.asyncio
async def test_instance_stream_with_missing_role_or_content(openai_service, mock_llm_service):
    """Test handling of messages with missing role or content"""

    async def mock_stream(request):
        # Should use default role 'user' and empty content if missing
        assert request.messages[0].role == "user"
        assert request.messages[0].content == ""
        assert request.messages[1].role == "assistant"
        assert request.messages[1].content == "Content only"
        yield ChatCompletionChunk(content="OK")

    mock_llm_service.stream_chat_completion = Mock(side_effect=mock_stream)

    messages = [
        {"content": ""},  # Missing role
        {"role": "assistant", "content": "Content only"},
    ]

    chunks = []
    async for chunk in openai_service.instance_stream_chat_completion(
            messages=messages,
            max_tokens=50,
            temperature=0.5
    ):
        chunks.append(chunk)

    assert chunks == ["OK"]
