from unittest.mock import patch, MagicMock, ANY

import pytest

from app.services.openai_service import OpenAIService


@pytest.mark.asyncio
async def test_stream_chat_completion():
    """Test for the stream_chat_completion method"""

    # Test messages
    test_messages = [
        {"role": "system", "content": "You are a helpful assistant"},
        {"role": "user", "content": "Tell me a short story"}
    ]

    # Test chunks for streaming response
    test_chunks = [
        MagicMock(choices=[MagicMock(delta=MagicMock(content="Once"))]),
        MagicMock(choices=[MagicMock(delta=MagicMock(content=" upon"))]),
        MagicMock(choices=[MagicMock(delta=MagicMock(content=" a"))]),
        MagicMock(choices=[MagicMock(delta=MagicMock(content=" time"))]),
        MagicMock(choices=[MagicMock(delta=MagicMock(content="."))])]

    # Mock for OpenAI client
    mock_client = MagicMock()

    # Create a normal iterable that simulates Stream behavior
    class MockStream:
        def __iter__(self):
            return iter(test_chunks)

    # Configure the mock to return our iterable object
    mock_client.chat.completions.create.return_value = MockStream()

    # Patch for AzureOpenAI class
    with patch('app.services.openai_service.AzureOpenAI', return_value=mock_client):
        # Collect results from stream
        result_chunks = []
        async for chunk in OpenAIService.stream_chat_completion(
                messages=test_messages,
                max_tokens=200,
                temperature=0.7
        ):
            result_chunks.append(chunk)

        # Verify we have the expected results
        assert result_chunks == ["Once", " upon", " a", " time", "."]

        # Verify the create method was called correctly
        mock_client.chat.completions.create.assert_called_once_with(
            model=ANY,  # We don't test the specific value here
            messages=test_messages,
            max_tokens=200,
            temperature=0.7,
            stream=True  # Verify the stream parameter is set to True
        )


@pytest.mark.asyncio
async def test_error_handling_in_stream_chat_completion():
    """Test for error handling in stream_chat_completion"""

    # Mock for OpenAI client that throws an exception
    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = Exception("Stream error")

    # Patch for AzureOpenAI class
    with patch('app.services.openai_service.AzureOpenAI', return_value=mock_client):
        # Try to collect results, but we should get an exception
        with pytest.raises(Exception) as excinfo:
            result_chunks = []
            async for chunk in OpenAIService.stream_chat_completion(
                    messages=[{"role": "user", "content": "test"}]
            ):
                result_chunks.append(chunk)

        assert "Stream error" in str(excinfo.value)
