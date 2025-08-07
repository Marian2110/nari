"""
Service for document processing and vector store integration
"""
import logging
import os
import tempfile
from pathlib import Path
from typing import List, Dict, Any, Optional

import chromadb
from azure.storage.blob import BlobServiceClient
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import (
    PyPDFLoader,
    UnstructuredPDFLoader,
    Docx2txtLoader,
    UnstructuredWordDocumentLoader,
    UnstructuredImageLoader
)
from langchain_community.vectorstores import Chroma
from langchain_core.embeddings import Embeddings
from openai import AzureOpenAI

from app.core.config import settings

logger = logging.getLogger(__name__)

# ===== HELPER CLASSES =====

class DocumentLoaderFactory:
    """Factory class for creating document loaders based on file type"""
    
    SUPPORTED_EXTENSIONS = {
        ".pdf": "pdf",
        ".docx": "docx", 
        ".doc": "docx",
        ".jpg": "image",
        ".jpeg": "image",
        ".png": "image"
    }
    
    @classmethod
    def create_loader(cls, file_path: Path):
        """Create appropriate document loader based on file extension"""
        file_extension = file_path.suffix.lower()
        
        if file_extension == ".pdf":
            return cls._create_pdf_loader(file_path)
        elif file_extension in [".docx", ".doc"]:
            return cls._create_docx_loader(file_path)
        elif file_extension in [".jpg", ".jpeg", ".png"]:
            return UnstructuredImageLoader(str(file_path), mode="elements")
        else:
            raise ValueError(f"Unsupported file extension: {file_extension}")
    
    @staticmethod
    def _create_pdf_loader(file_path: Path):
        """Create PDF loader with fallback strategy"""
        try:
            # Try UnstructuredPDFLoader first
            return UnstructuredPDFLoader(str(file_path))
        except Exception as e:
            logger.warning(f"UnstructuredPDFLoader failed: {e}. Trying PyPDFLoader.")
            return PyPDFLoader(str(file_path))
    
    @staticmethod
    def _create_docx_loader(file_path: Path):
        """Create DOCX loader with fallback strategy"""
        try:
            # Try Docx2txtLoader first (requires docx2txt)
            return Docx2txtLoader(str(file_path))
        except Exception as e:
            logger.warning(f"Docx2txtLoader failed: {e}. Trying UnstructuredWordDocumentLoader.")
            # Fallback to UnstructuredWordDocumentLoader
            try:
                return UnstructuredWordDocumentLoader(str(file_path))
            except Exception as e2:
                logger.error(f"All DOCX loaders failed: {e2}")
                raise ValueError(f"Cannot process DOCX file {file_path}. Error: {e2}")
    
    @classmethod
    def get_supported_extensions(cls) -> List[str]:
        """Get list of supported file extensions"""
        return list(cls.SUPPORTED_EXTENSIONS.keys())


class BlobStorageManager:
    """Manager for Azure Blob Storage operations"""
    
    def __init__(self, connection_string: str, container_name: str):
        self.container_name = container_name
        self.blob_service_client = None
        
        if connection_string:
            try:
                self.blob_service_client = BlobServiceClient.from_connection_string(connection_string)
                logger.info("Successfully connected to Azure Blob Storage")
            except Exception as e:
                logger.error(f"Failed to connect to Azure Blob Storage: {e}")
    
    def is_available(self) -> bool:
        """Check if blob storage is available"""
        return self.blob_service_client is not None
    
    def list_blobs(self, prefix: str = None) -> List[Dict[str, Any]]:
        """List all blobs in the container"""
        if not self.is_available():
            logger.error("Azure Blob Storage client not initialized")
            return []
        
        try:
            container_client = self.blob_service_client.get_container_client(self.container_name)
            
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
    
    def download_to_temp(self, blob_name: str) -> str:
        """Download a blob to a temporary file"""
        if not self.is_available():
            raise ValueError("Azure Blob Storage client not initialized")
        
        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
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


class DocumentChunker:
    """Handles document chunking operations"""
    
    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap
        )
    
    def chunk_documents(self, documents: List[Any], source_filename: str) -> List[Dict[str, Any]]:
        """Split documents into chunks and add metadata"""
        document_chunks = self.text_splitter.split_documents(documents)
        
        file_extension = Path(source_filename).suffix.lower()
        for chunk in document_chunks:
            chunk.metadata["source"] = source_filename
            chunk.metadata["file_type"] = file_extension
        
        return document_chunks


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
        # Initialize helper components - IMPROVED CHUNKING for educational content
        self.document_chunker = DocumentChunker(chunk_size=500, chunk_overlap=100)
        self.blob_storage = BlobStorageManager(
            settings.AZURE_STORAGE_CONNECTION_STRING,
            settings.AZURE_STORAGE_CONTAINER_NAME
        )
        
        # Initialize embeddings
        self.embeddings = AzureOpenAIEmbeddingsCustom(
            deployment=settings.AZURE_OPENAI_EMBEDDINGS_DEPLOYMENT_NAME,
            endpoint=settings.AZURE_OPENAI_EMBEDDINGS_ENDPOINT,
            api_key=settings.AZURE_OPENAI_EMBEDDINGS_API_KEY,
            api_version=settings.AZURE_OPENAI_EMBEDDINGS_API_VERSION
        )

        # Initialize vector store
        chroma_client = chromadb.HttpClient(
            host=settings.CHROMA_DB_HOST,
            port=settings.CHROMA_DB_PORT
        )
        logger.info(f"Connected to ChromaDB server at {settings.CHROMA_DB_HOST}:{settings.CHROMA_DB_PORT}")

        self.vector_store = Chroma(
            client=chroma_client,
            embedding_function=self.embeddings
        )
        
        # Keep legacy blob_service_client for backward compatibility
        self.blob_service_client = self.blob_storage.blob_service_client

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
        
        try:
            # Use DocumentLoaderFactory to create appropriate loader
            loader = DocumentLoaderFactory.create_loader(file_path)
            documents = loader.load()
            
            # Use DocumentChunker to chunk the documents
            document_chunks = self.document_chunker.chunk_documents(documents, file_path.name)
            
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
        file_name = Path(file_path).name
        logger.info(f"📄 Starting processing for document: '{file_name}'")
        
        try:
            document_chunks = self.process_document(file_path)
            logger.info(f"📄 Successfully processed document '{file_name}' into {len(document_chunks)} chunks")
            
            self.add_documents(document_chunks)
            logger.info(f"✅ Successfully added document '{file_name}' to vector store")
        except Exception as e:
            logger.error(f"❌ Failed to process and add document '{file_name}': {str(e)}")
            raise

    def process_directory(self, directory_path: str, recursive: bool = True) -> None:
        """Process all documents in a directory

        Args:
            directory_path: Path to the directory
            recursive: Whether to process subdirectories recursively
        """
        directory = Path(directory_path)
        supported_extensions = DocumentLoaderFactory.get_supported_extensions()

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
        logger.info(f"🔍 Starting similarity search for query: '{query[:100]}{'...' if len(query) > 100 else ''}' (k={k})")
        
        try:
            results = self.vector_store.similarity_search_with_relevance_scores(query, k=k)
            logger.info(f"🔍 Found {len(results)} similarity matches for query")
            
            # Log all scores for debugging - this helps understand threshold filtering
            if results:
                scores = [score for _, score in results]
                max_score = max(scores)
                min_score = min(scores)
                avg_score = sum(scores) / len(scores)
                logger.info(f"🔍 Similarity scores: max={max_score:.3f}, min={min_score:.3f}, avg={avg_score:.3f}")
            
            # Log top results for debugging
            for i, (doc, score) in enumerate(results[:3], 1):
                source = doc.metadata.get('source', 'Unknown')
                logger.debug(f"🔍 Result {i}: {source} (score: {score:.3f})")
            
            return [
                {
                    "content": doc.page_content,
                    "metadata": doc.metadata,
                    "score": score
                }
                for doc, score in results
            ]
        except Exception as e:
            logger.error(f"❌ Error searching vector store with query '{query}': {str(e)}")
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
        logger.info("📁 Retrieving all documents from vector store")
        
        try:
            results = self.vector_store.get()
            documents = []

            if results and results.get("ids") and results.get("metadatas"):
                logger.debug(f"📁 Found {len(results['ids'])} total document chunks in vector store")
                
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

            logger.info(f"📁 Retrieved {len(unique_sources)} unique documents from vector store")
            
            # Log sample documents for debugging
            for i, doc in enumerate(list(unique_sources.values())[:5], 1):
                logger.debug(f"📁 Document {i}: {doc['source']} ({doc['chunk_count']} chunks, {doc['file_type']})")

            return list(unique_sources.values())

        except Exception as e:
            logger.error(f"❌ Error listing documents: {str(e)}")
            raise
