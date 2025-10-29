"""
Azure OpenAI Embeddings service using official Azure OpenAI SDK.
Implements embed_documents and embed_query for use across services.
"""
import logging
from typing import List

from langchain_core.embeddings import Embeddings
from openai import AzureOpenAI

logger = logging.getLogger(__name__)


class AzureOpenAIEmbeddingsCustom(Embeddings):
    """Custom Azure OpenAI Embeddings class that uses the Azure OpenAI client."""

    def __init__(self,
                 deployment: str,
                 endpoint: str,
                 api_key: str,
                 api_version: str,
                 dimensions: int = 1536):
        """
        Args:
            deployment: Embeddings model deployment name
            endpoint: Azure OpenAI endpoint
            api_key: Azure OpenAI API key
            api_version: Azure OpenAI API version
            dimensions: Embedding vector dimensions
        """
        self.deployment = deployment
        self.dimensions = dimensions
        self.client = AzureOpenAI(
            api_version=api_version,
            azure_endpoint=endpoint,
            api_key=api_key
        )

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts with batching and simple retry."""
        import time

        try:
            valid_texts = [t.strip() for t in texts if t and t.strip()]
            if not valid_texts:
                logger.warning("No valid texts to embed")
                return []

            batch_size = 100
            delay_between_batches = 5.0
            all_embeddings: List[List[float]] = []

            for i in range(0, len(valid_texts), batch_size):
                batch_texts = valid_texts[i:i + batch_size]
                if i > 0:
                    time.sleep(delay_between_batches)
                try:
                    resp = self.client.embeddings.create(input=batch_texts, model=self.deployment)
                    all_embeddings.extend([item.embedding for item in resp.data])
                except Exception as e:
                    if "429" in str(e) or "rate" in str(e).lower():
                        time.sleep(30)
                        resp = self.client.embeddings.create(input=batch_texts, model=self.deployment)
                        all_embeddings.extend([item.embedding for item in resp.data])
                    else:
                        raise

            return all_embeddings
        except Exception as e:
            logger.error(f"Error embedding documents: {e}")
            raise

    def embed_query(self, text: str) -> List[float]:
        """Generate embedding for a single query string."""
        try:
            response = self.client.embeddings.create(input=[text], model=self.deployment)
            return response.data[0].embedding
        except Exception as e:
            logger.error(f"Error embedding query: {e}")
            raise
