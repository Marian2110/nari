"""
Azure OpenAI Embedding Service - Single responsibility for embedding generation
"""

import logging
import time
from typing import List

from openai import AzureOpenAI

from app.application.interfaces.document_processing import IEmbeddingService
from app.core.config import settings

logger = logging.getLogger(__name__)


class AzureOpenAIEmbeddingService(IEmbeddingService):
    """
    Azure OpenAI embedding service with intelligent batching and rate limiting.
    
    Single Responsibility: Generate embeddings using Azure OpenAI API only.
    No dependencies on document processing or vector storage.
    """
    
    def __init__(self, 
                 deployment: str = None,
                 endpoint: str = None,
                 api_key: str = None,
                 api_version: str = None,
                 batch_size: int = 50,
                 batch_delay: float = 5.0):
        """
        Initialize Azure OpenAI embedding service.
        
        Args:
            deployment: Azure OpenAI deployment name
            endpoint: Azure OpenAI endpoint
            api_key: Azure OpenAI API key
            api_version: Azure OpenAI API version
            batch_size: Number of texts per batch
            batch_delay: Delay between batches in seconds
        """
        self.deployment = deployment or settings.AZURE_OPENAI_EMBEDDINGS_DEPLOYMENT_NAME
        self.batch_size = batch_size
        self.batch_delay = batch_delay
        
        self.client = AzureOpenAI(
            api_version=api_version or settings.AZURE_OPENAI_EMBEDDINGS_API_VERSION,
            azure_endpoint=endpoint or settings.AZURE_OPENAI_EMBEDDINGS_ENDPOINT,
            api_key=api_key or settings.AZURE_OPENAI_EMBEDDINGS_API_KEY
        )
        
        logger.info(f"✅ AzureOpenAIEmbeddingService initialized (deployment: {self.deployment})")
    
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple documents with intelligent batching.
        
        Args:
            texts: List of texts to embed
            
        Returns:
            List of embedding vectors
        """
        logger.info(f"🔄 Generating embeddings for {len(texts)} texts with intelligent batching")
        
        try:
            # Filter out empty texts
            valid_texts = [text.strip() for text in texts if text.strip()]
            if not valid_texts:
                logger.warning("No valid texts to embed")
                return []
            
            logger.info(f"🔄 Filtered to {len(valid_texts)} valid texts")
            
            # Process in batches to respect rate limits
            # Azure OpenAI: 120 requests per 10 seconds = 12 RPS
            # To be safe, use configurable batching
            all_embeddings = []
            total_batches = (len(valid_texts) + self.batch_size - 1) // self.batch_size
            
            logger.info(f"🔄 Processing {len(valid_texts)} texts in {total_batches} batches of {self.batch_size}")
            
            for i in range(0, len(valid_texts), self.batch_size):
                batch_num = (i // self.batch_size) + 1
                batch_texts = valid_texts[i:i + self.batch_size]
                
                logger.info(f"🔄 Processing batch {batch_num}/{total_batches} ({len(batch_texts)} texts)")
                
                # Add delay between batches (except first batch)
                if i > 0:
                    logger.debug(f"⏳ Waiting {self.batch_delay}s between batches to respect rate limits")
                    time.sleep(self.batch_delay)
                
                try:
                    batch_embeddings = self._embed_batch(batch_texts)
                    all_embeddings.extend(batch_embeddings)
                    
                    logger.info(f"✅ Batch {batch_num}/{total_batches} completed ({len(batch_embeddings)} embeddings)")
                    
                except Exception as batch_error:
                    logger.error(f"❌ Batch {batch_num} failed: {batch_error}")
                    
                    # If rate limited, wait longer and retry once
                    if self._is_rate_limit_error(batch_error):
                        logger.warning(f"⏳ Rate limited on batch {batch_num}, waiting 30s and retrying...")
                        time.sleep(30)
                        
                        try:
                            batch_embeddings = self._embed_batch(batch_texts)
                            all_embeddings.extend(batch_embeddings)
                            logger.info(f"✅ Batch {batch_num} retry succeeded")
                        except Exception as retry_error:
                            logger.error(f"❌ Batch {batch_num} retry failed: {retry_error}")
                            raise retry_error
                    else:
                        raise batch_error
            
            logger.info(f"✅ Successfully generated {len(all_embeddings)} embeddings across {total_batches} batches")
            return all_embeddings
            
        except Exception as e:
            logger.error(f"❌ Error in batch embedding processing: {e}")
            raise
    
    def embed_query(self, text: str) -> List[float]:
        """
        Generate embedding for a single query.
        
        Args:
            text: Query text to embed
            
        Returns:
            Embedding vector
        """
        try:
            logger.debug(f"🔄 Embedding query: '{text[:50]}...'")
            
            response = self.client.embeddings.create(
                input=[text],
                model=self.deployment
            )
            
            embedding = response.data[0].embedding
            logger.debug(f"✅ Generated embedding for query ({len(embedding)} dimensions)")
            
            return embedding
            
        except Exception as e:
            logger.error(f"❌ Error embedding query: {e}")
            raise
    
    def _embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Embed a batch of texts.
        
        Args:
            texts: Batch of texts to embed
            
        Returns:
            List of embeddings for the batch
        """
        response = self.client.embeddings.create(
            input=texts,
            model=self.deployment
        )
        
        return [item.embedding for item in response.data]
    
    def _is_rate_limit_error(self, error: Exception) -> bool:
        """
        Check if error is related to rate limiting.
        
        Args:
            error: Exception to check
            
        Returns:
            True if error is rate limit related
        """
        error_str = str(error).lower()
        return "429" in error_str or "rate" in error_str or "limit" in error_str
    
    def get_embedding_dimensions(self) -> int:
        """Get the dimension size of embeddings from this service"""
        # Azure text-embedding-3-small has 1536 dimensions
        return 1536
    
    def get_deployment_info(self) -> dict:
        """Get information about the deployment configuration"""
        return {
            "deployment": self.deployment,
            "batch_size": self.batch_size,
            "batch_delay": self.batch_delay,
            "dimensions": self.get_embedding_dimensions()
        }
