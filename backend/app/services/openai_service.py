"""
Service for interacting with Azure OpenAI API using the latest OpenAI v1.x client
"""
from openai.lib.azure import AzureOpenAI

from app.core.config import settings


class OpenAIService:
    """Service for handling Azure OpenAI API interactions"""

    @staticmethod
    async def stream_chat_completion(messages, max_tokens=4096, temperature=1.0):
        """
        Stream a chat completion using Azure OpenAI

        Args:
            messages: List of message objects in OpenAI format
            max_tokens: Maximum number of tokens to generate
            temperature: Controls randomness (0-1)

        Returns:
            An async generator yielding completion chunks as they arrive
        """
        try:
            client = AzureOpenAI(
                api_key=settings.AZURE_OPENAI_API_KEY,
                api_version=settings.AZURE_OPENAI_API_VERSION,
                azure_endpoint=settings.AZURE_OPENAI_ENDPOINT
            )

            response = client.chat.completions.create(
                model=settings.AZURE_OPENAI_DEPLOYMENT_NAME,
                messages=messages,
                max_tokens=max_tokens,
                temperature=temperature,
                stream=True
            )

            for chunk in response:
                if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content is not None:
                    yield chunk.choices[0].delta.content

        except Exception as e:
            print(f"Error streaming chat completion: {str(e)}")
            yield f"Error: {str(e)}"
            raise
