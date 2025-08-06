"""
Service for document processing and vector store integration
"""
import logging
import os
import tempfile
import time
from pathlib import Path
from typing import List, Dict, Any, Optional

from azure.storage.blob import BlobServiceClient
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import (
    PyPDFLoader,
    UnstructuredPDFLoader,
    Docx2txtLoader,
    UnstructuredImageLoader
)
from langchain_community.vectorstores import Chroma
import chromadb
from langchain_core.embeddings import Embeddings
from openai import AzureOpenAI

from app.core.config import settings

logger = logging.getLogger(__name__)

class AzureOpenAIEmbeddingsCustom(Embeddings):
    """Custom Azure OpenAI Embeddings class that uses the new Azure OpenAI client"""

    def __init__(self,
                 deployment: str,
                 endpoint: str,
                 api_key: str,
                 api_version: str,
                 dimensions: int = 1536):
        """Initialize the Azure OpenAI Embeddings

        Args:
            deployment: The deployment name for the embeddings model
            endpoint: The Azure OpenAI endpoint
            api_key: The Azure OpenAI API key
            api_version: The Azure OpenAI API version
            dimensions: The dimensions of the embeddings
        """
        self.deployment = deployment
        self.dimensions = dimensions
        self.client = AzureOpenAI(
            api_version=api_version,
            azure_endpoint=endpoint,
            api_key=api_key
        )

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Embed documents using the Azure OpenAI API

        Args:
            texts: List of texts to embed

        Returns:
            List of embeddings
        """
        try:
            response = self.client.embeddings.create(
                input=texts,
                model=self.deployment
            )
            return [item.embedding for item in response.data]
        except Exception as e:
            logger.error(f"Error embedding documents: {e}")
            raise

    def embed_query(self, text: str) -> List[float]:
        """Embed a query using the Azure OpenAI API

        Args:
            text: Text to embed

        Returns:
            Embedding
        """
        try:
            response = self.client.embeddings.create(
                input=[text],
                model=self.deployment
            )
            return response.data[0].embedding
        except Exception as e:
            logger.error(f"Error embedding query: {e}")
            raise

class DocumentProcessingService:
    """Service for processing documents and storing them in the vector store"""

    def __init__(self):
        """Initialize the document processing service
        
        Always connects to ChromaDB server running in Docker container.
        """
        self.chunk_size = 1000
        self.chunk_overlap = 200

        self.embeddings = AzureOpenAIEmbeddingsCustom(
            deployment=settings.AZURE_OPENAI_EMBEDDINGS_DEPLOYMENT_NAME,
            endpoint=settings.AZURE_OPENAI_EMBEDDINGS_ENDPOINT,
            api_key=settings.AZURE_OPENAI_EMBEDDINGS_API_KEY,
            api_version=settings.AZURE_OPENAI_EMBEDDINGS_API_VERSION
        )

        # Initialize Chroma client based on settings
        
        # Use HttpClient to connect to a remote ChromaDB server
        chroma_client = chromadb.HttpClient(
            host=settings.CHROMA_DB_HOST,
            port=settings.CHROMA_DB_PORT
        )
        logger.info(f"Connected to ChromaDB server at {settings.CHROMA_DB_HOST}:{settings.CHROMA_DB_PORT}")

        # Set up ChromaDB vector store
        self.vector_store = Chroma(
            client=chroma_client,
            embedding_function=self.embeddings
        )

        self.blob_service_client = None
        if settings.AZURE_STORAGE_CONNECTION_STRING:
            try:
                self.blob_service_client = BlobServiceClient.from_connection_string(
                    settings.AZURE_STORAGE_CONNECTION_STRING
                )
                logger.info("Successfully connected to Azure Blob Storage")
            except Exception as e:
                logger.error(f"Failed to connect to Azure Blob Storage: {e}")


    def list_blobs(self, prefix: str = None) -> List[Dict[str, Any]]:
        """List all blobs in the container

        Args:
            prefix: Optional prefix to filter blobs

        Returns:
            List of blob information dictionaries
        """
        if not self.blob_service_client:
            logger.error("Azure Blob Storage client not initialized")
            return []

        try:
            container_client = self.blob_service_client.get_container_client(
                settings.AZURE_STORAGE_CONTAINER_NAME
            )

            blob_list = []
            for blob in container_client.list_blobs(name_starts_with=prefix):
                blob_list.append({
                    "name": blob.name,
                    "size": blob.size,
                    "last_modified": blob.last_modified,
                    "content_type": blob.content_settings.content_type
                })

            return blob_list

        except Exception as e:
            logger.error(f"Error listing blobs: {e}")
            return []

    def download_blob_to_temp(self, blob_name: str) -> str:
        """Download a blob to a temporary file

        Args:
            blob_name: Name of the blob to download

        Returns:
            Path to the temporary file
        """
        if not self.blob_service_client:
            raise ValueError("Azure Blob Storage client not initialized")

        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=settings.AZURE_STORAGE_CONTAINER_NAME,
                blob=blob_name
            )

            tmp_dir = tempfile.gettempdir()
            tmp_path = os.path.join(tmp_dir, blob_name)

            with open(tmp_path, "wb") as file:
                download_stream = blob_client.download_blob()
                file.write(download_stream.readall())

            logger.info(f"Downloaded blob {blob_name} to {tmp_path}")
            return tmp_path

        except Exception as e:
            logger.error(f"Error downloading blob {blob_name}: {e}")
            raise

    def process_blob(self, blob_name: str) -> None:
        """Process a blob and add it to the vector store

        Args:
            blob_name: Name of the blob to process
        """
        try:
            temp_file_path = self.download_blob_to_temp(blob_name)

            self.process_and_add_document(temp_file_path)

            os.unlink(temp_file_path)

            logger.info(f"Successfully processed blob {blob_name}")

        except Exception as e:
            logger.error(f"Error processing blob {blob_name}: {e}")
            if 'temp_file_path' in locals() and os.path.exists(temp_file_path):
                os.unlink(temp_file_path)
            raise

    def process_all_blobs(self, prefix: str = None, extensions: List[str] = None) -> Dict[str, Any]:
        """Process all blobs in the container that match the criteria

        Args:
            prefix: Optional prefix to filter blobs
            extensions: Optional list of file extensions to filter blobs

        Returns:
            Dictionary with processing results
        """
        if not extensions:
            extensions = [".pdf", ".docx", ".doc", ".jpg", ".jpeg", ".png"]

        blobs = self.list_blobs(prefix)
        processed = []
        failed = []

        for blob_info in blobs:
            blob_name = blob_info["name"]
            _, ext = os.path.splitext(blob_name.lower())

            if ext not in extensions:
                continue

            try:
                self.process_blob(blob_name)
                processed.append(blob_name)
            except Exception as e:
                failed.append({"name": blob_name, "error": str(e)})

        return {
            "processed": processed,
            "failed": failed,
            "total_processed": len(processed),
            "total_failed": len(failed)
        }

    def process_document(self, file_path: str) -> List[Dict[str, Any]]:
        """Process a document and return the chunks

        Args:
            file_path: Path to the document

        Returns:
            List of document chunks with metadata
        """
        file_path = Path(file_path)
        file_extension = file_path.suffix.lower()

        try:
            if file_extension == ".pdf":
                try:
                    loader = UnstructuredPDFLoader(str(file_path))
                    documents = loader.load()
                except Exception as e:
                    logger.warning(f"UnstructuredPDFLoader failed: {e}. Trying PyPDFLoader.")
                    loader = PyPDFLoader(str(file_path))
                    documents = loader.load()
            elif file_extension in [".docx", ".doc"]:
                loader = Docx2txtLoader(str(file_path))
                documents = loader.load()
            elif file_extension in [".jpg", ".jpeg", ".png"]:
                loader = UnstructuredImageLoader(str(file_path), mode="elements")
                documents = loader.load()
            else:
                raise ValueError(f"Unsupported file extension: {file_extension}")

            text_splitter = RecursiveCharacterTextSplitter(
                chunk_size=self.chunk_size,
                chunk_overlap=self.chunk_overlap
            )
            document_chunks = text_splitter.split_documents(documents)

            for chunk in document_chunks:
                chunk.metadata["source"] = file_path.name
                chunk.metadata["file_type"] = file_extension

            return document_chunks

        except Exception as e:
            logger.error(f"Error processing document {file_path}: {e}")
            raise

    def add_documents(self, documents: List[Dict[str, Any]]) -> None:
        """Add documents to the vector store

        Args:
            documents: List of document chunks with metadata
        """
        try:
            self.vector_store.add_documents(documents)
            logger.info(f"Added {len(documents)} chunks to the vector store")
        except Exception as e:
            logger.error(f"Error adding documents to vector store: {e}")
            raise

    def process_and_add_document(self, file_path: str) -> None:
        """Process a document and add it to the vector store

        Args:
            file_path: Path to the document
        """
        document_chunks = self.process_document(file_path)
        self.add_documents(document_chunks)

    def process_directory(self, directory_path: str, recursive: bool = True) -> None:
        """Process all documents in a directory

        Args:
            directory_path: Path to the directory
            recursive: Whether to process subdirectories recursively
        """
        directory = Path(directory_path)
        supported_extensions = [".pdf", ".docx", ".doc", ".jpg", ".jpeg", ".png"]

        if recursive:
            files = [f for f in directory.glob("**/*") if f.is_file() and f.suffix.lower() in supported_extensions]
        else:
            files = [f for f in directory.glob("*") if f.is_file() and f.suffix.lower() in supported_extensions]

        logger.info(f"Found {len(files)} documents to process in {directory_path}")

        for file in files:
            try:
                self.process_and_add_document(str(file))
                logger.info(f"Successfully processed {file}")
            except Exception as e:
                logger.error(f"Error processing {file}: {e}")

    def similarity_search(self, query: str, k: int = 5) -> List[Dict[str, Any]]:
        """Search the vector store for similar documents

        Args:
            query: Query string
            k: Number of results to return

        Returns:
            List of document chunks with similarity scores and metadata
        """
        try:
            results = self.vector_store.similarity_search_with_relevance_scores(query, k=k)
            return [
                {
                    "content": doc.page_content,
                    "metadata": doc.metadata,
                    "score": score
                }
                for doc, score in results
            ]
        except Exception as e:
            logger.error(f"Error searching vector store: {e}")
            raise

    def delete_documents_by_sources(self, sources_to_delete) -> Optional[int]:
        results = self.vector_store.get()

        ids_to_delete: List[str] = []
        if results and results.get("ids") and results.get("metadatas"):
            for doc_id, metadata in zip(results["ids"], results["metadatas"]):
                source = metadata.get("source")
                if source in sources_to_delete:
                    ids_to_delete.append(doc_id)

        if ids_to_delete:
            logger.info(f"Deleting {len(ids_to_delete)} documents from vector store")
            self.vector_store.delete(ids=ids_to_delete)
            return len(ids_to_delete)

        return None

    def list_all_documents(self) -> List[Dict[str, Any]]:
        """List all documents in the vector store with their metadata
        
        Returns:
            List of documents with their metadata
        """
        try:
            results = self.vector_store.get()
            documents = []
            
            if results and results.get("ids") and results.get("metadatas"):
                for doc_id, metadata in zip(results["ids"], results["metadatas"]):
                    documents.append({
                        "id": doc_id,
                        "source": metadata.get("source", "Unknown"),
                        "file_type": metadata.get("file_type", "Unknown"),
                        "metadata": metadata
                    })
            
            # Group by source to get unique documents
            unique_sources = {}
            for doc in documents:
                source = doc["source"]
                if source not in unique_sources:
                    unique_sources[source] = {
                        "source": source,
                        "file_type": doc["file_type"],
                        "chunk_count": 1,
                        "metadata": doc["metadata"]
                    }
                else:
                    unique_sources[source]["chunk_count"] += 1
            
            return list(unique_sources.values())
            
        except Exception as e:
            logger.error(f"Error listing documents: {e}")
            raise
