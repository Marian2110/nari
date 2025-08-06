import os
import shutil
import tempfile
from unittest.mock import patch, MagicMock, Mock, mock_open
from pathlib import Path

import pytest

from app.services.document_service import DocumentProcessingService, AzureOpenAIEmbeddingsCustom


@pytest.fixture
def document_service():
    """Fixture for DocumentProcessingService with mocked dependencies."""
    test_db_dir = "data/test_chroma_db"

    with patch('app.services.document_service.AzureOpenAIEmbeddingsCustom'), \
            patch('app.services.document_service.Chroma'), \
            patch('app.services.document_service.BlobServiceClient'), \
            patch('app.services.document_service.chromadb.HttpClient'), \
            patch('os.makedirs'):  # Prevent directory creation during init

        service = DocumentProcessingService()
        service.vector_store = MagicMock()
        service.blob_service_client = MagicMock()
        yield service

    # Teardown: clean up the created directory after tests are done
    if os.path.exists(test_db_dir):
        shutil.rmtree(test_db_dir)


# Test AzureOpenAIEmbeddingsCustom class
@patch('app.services.document_service.AzureOpenAI')
def test_embeddings_client_embed_documents(mock_azure_openai):
    """Test embedding documents with AzureOpenAIEmbeddingsCustom."""
    # Setup mock
    mock_client = MagicMock()
    mock_azure_openai.return_value = mock_client
    mock_response = MagicMock()
    mock_response.data = [MagicMock(embedding=[0.1, 0.2, 0.3]), MagicMock(embedding=[0.4, 0.5, 0.6])]
    mock_client.embeddings.create.return_value = mock_response

    # Create embeddings client
    embeddings = AzureOpenAIEmbeddingsCustom(
        deployment="test-deployment",
        endpoint="https://test.openai.azure.com/",
        api_key="test-key",
        api_version="2023-05-15"
    )

    # Test embed_documents
    result = embeddings.embed_documents(["text1", "text2"])

    assert result == [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]
    mock_client.embeddings.create.assert_called_once_with(
        input=["text1", "text2"],
        model="test-deployment"
    )


@patch('app.services.document_service.AzureOpenAI')
def test_embeddings_client_embed_query(mock_azure_openai):
    """Test embedding a single query with AzureOpenAIEmbeddingsCustom."""
    # Setup mock
    mock_client = MagicMock()
    mock_azure_openai.return_value = mock_client
    mock_response = MagicMock()
    mock_response.data = [MagicMock(embedding=[0.1, 0.2, 0.3])]
    mock_client.embeddings.create.return_value = mock_response

    # Create embeddings client
    embeddings = AzureOpenAIEmbeddingsCustom(
        deployment="test-deployment",  
        endpoint="https://test.openai.azure.com/",
        api_key="test-key",
        api_version="2023-05-15"
    )

    # Test embed_query
    result = embeddings.embed_query("test query")

    assert result == [0.1, 0.2, 0.3]
    mock_client.embeddings.create.assert_called_once_with(
        input=["test query"],
        model="test-deployment"
    )


@patch('app.services.document_service.AzureOpenAI')
def test_embeddings_client_error_handling(mock_azure_openai):
    """Test error handling in embeddings client."""
    # Setup mock to raise exception
    mock_client = MagicMock()
    mock_azure_openai.return_value = mock_client
    mock_client.embeddings.create.side_effect = Exception("API Error")

    embeddings = AzureOpenAIEmbeddingsCustom(
        deployment="test-deployment",
        endpoint="https://test.openai.azure.com/",
        api_key="test-key",
        api_version="2023-05-15"
    )

    # Test that exceptions are re-raised
    with pytest.raises(Exception, match="API Error"):
        embeddings.embed_documents(["text"])

    with pytest.raises(Exception, match="API Error"):
        embeddings.embed_query("query")


# Test DocumentProcessingService methods
@patch('app.services.document_service.UnstructuredPDFLoader')
@patch('app.services.document_service.Docx2txtLoader')
@patch('app.services.document_service.UnstructuredImageLoader')
@patch('app.services.document_service.PyPDFLoader')
def test_process_document_selects_correct_loader(mock_pypdf_loader, mock_image_loader, mock_docx_loader, mock_pdf_loader, document_service):
    """Test that process_document selects the correct loader based on file extension."""
    # Setup mocks
    mock_pdf_loader.return_value.load.return_value = [MagicMock(page_content="PDF content", metadata={})]
    mock_docx_loader.return_value.load.return_value = [MagicMock(page_content="DOCX content", metadata={})]
    mock_image_loader.return_value.load.return_value = [MagicMock(page_content="Image content", metadata={})]

    with patch('app.services.document_service.RecursiveCharacterTextSplitter') as mock_splitter:
        mock_chunk = MagicMock()
        mock_chunk.metadata = {}
        mock_splitter.return_value.split_documents.return_value = [mock_chunk]

        # Test PDF
        result = document_service.process_document("test.pdf")
        mock_pdf_loader.assert_called_with(str(Path("test.pdf")))
        assert len(result) == 1
        assert result[0].metadata["source"] == "test.pdf"
        assert result[0].metadata["file_type"] == ".pdf"

        # Test DOCX
        document_service.process_document("test.docx")
        mock_docx_loader.assert_called_with(str(Path("test.docx")))

        # Test image
        document_service.process_document("test.png")
        mock_image_loader.assert_called_with(str(Path("test.png")), mode="elements")

    # Test unsupported format
    with pytest.raises(ValueError, match="Unsupported file extension: .txt"):
        document_service.process_document("test.txt")


@patch('app.services.document_service.UnstructuredPDFLoader')
@patch('app.services.document_service.PyPDFLoader')
def test_process_document_pdf_fallback(mock_pypdf_loader, mock_pdf_loader, document_service):
    """Test PDF processing with fallback to PyPDFLoader when UnstructuredPDFLoader fails."""
    # Setup UnstructuredPDFLoader to fail
    mock_pdf_loader.side_effect = Exception("Unstructured failed")
    mock_pypdf_loader.return_value.load.return_value = [MagicMock(page_content="PDF content", metadata={})]

    with patch('app.services.document_service.RecursiveCharacterTextSplitter') as mock_splitter:
        mock_chunk = MagicMock()
        mock_chunk.metadata = {}
        mock_splitter.return_value.split_documents.return_value = [mock_chunk]

        result = document_service.process_document("test.pdf")
        
        # Should try UnstructuredPDFLoader first, then fall back to PyPDFLoader
        mock_pdf_loader.assert_called_once()
        mock_pypdf_loader.assert_called_once_with(str(Path("test.pdf")))
        assert len(result) == 1


def test_add_documents(document_service):
    """Test adding documents to vector store."""
    mock_documents = [MagicMock(), MagicMock()]
    
    document_service.add_documents(mock_documents)
    
    document_service.vector_store.add_documents.assert_called_once_with(mock_documents)


def test_add_documents_error(document_service):
    """Test error handling when adding documents fails."""
    document_service.vector_store.add_documents.side_effect = Exception("Vector store error")
    
    with pytest.raises(Exception, match="Vector store error"):
        document_service.add_documents([MagicMock()])


@patch('app.services.document_service.DocumentProcessingService.process_document')
@patch('app.services.document_service.DocumentProcessingService.add_documents')
def test_process_and_add_document_success(mock_add_documents, mock_process_document, document_service):
    """Test the successful processing and addition of a document."""
    file_path = "dummy/test.pdf"
    mock_chunks = [MagicMock()]
    mock_process_document.return_value = mock_chunks

    document_service.process_and_add_document(file_path)

    mock_process_document.assert_called_once_with(file_path)
    mock_add_documents.assert_called_once_with(mock_chunks)


def test_similarity_search(document_service):
    """Test the similarity search functionality."""
    query = "test query"
    k = 3
    mock_doc = MagicMock()
    mock_doc.page_content = "result1"
    mock_doc.metadata = {"source": "test.pdf"}
    document_service.vector_store.similarity_search_with_relevance_scores.return_value = [
        (mock_doc, 0.9)
    ]

    results = document_service.similarity_search(query, k=k)

    document_service.vector_store.similarity_search_with_relevance_scores.assert_called_once_with(query, k=k)
    assert len(results) == 1
    assert results[0]['content'] == 'result1'
    assert results[0]['metadata'] == {"source": "test.pdf"}
    assert results[0]['score'] == 0.9


def test_similarity_search_error(document_service):
    """Test error handling in similarity search."""
    document_service.vector_store.similarity_search_with_relevance_scores.side_effect = Exception("Search error")
    
    with pytest.raises(Exception, match="Search error"):
        document_service.similarity_search("query")


def test_list_all_documents(document_service):
    """Test listing all documents in the vector store."""
    document_service.vector_store.get.return_value = {
        "ids": ["id1", "id2", "id3"],
        "metadatas": [
            {"source": "doc1.pdf", "file_type": ".pdf"},
            {"source": "doc1.pdf", "file_type": ".pdf"},  # Same document, different chunk
            {"source": "doc2.docx", "file_type": ".docx"}
        ]
    }

    documents = document_service.list_all_documents()

    assert len(documents) == 2  # Should be grouped by source
    
    # Find the PDF document
    pdf_doc = next(doc for doc in documents if doc["source"] == "doc1.pdf")
    assert pdf_doc["chunk_count"] == 2
    assert pdf_doc["file_type"] == ".pdf"
    
    # Find the DOCX document
    docx_doc = next(doc for doc in documents if doc["source"] == "doc2.docx")
    assert docx_doc["chunk_count"] == 1
    assert docx_doc["file_type"] == ".docx"


def test_list_all_documents_empty(document_service):
    """Test listing documents when vector store is empty."""
    document_service.vector_store.get.return_value = {
        "ids": [],
        "metadatas": []
    }

    documents = document_service.list_all_documents()
    assert documents == []


def test_list_all_documents_error(document_service):
    """Test error handling when listing documents fails."""
    document_service.vector_store.get.side_effect = Exception("Database error")
    
    with pytest.raises(Exception, match="Database error"):
        document_service.list_all_documents()


def test_delete_documents_by_sources(document_service):
    """Test deleting documents by source."""
    document_service.vector_store.get.return_value = {
        "ids": ["id1", "id2", "id3"],
        "metadatas": [
            {"source": "doc1.pdf"},
            {"source": "doc2.pdf"}, 
            {"source": "doc3.pdf"}
        ]
    }

    deleted_count = document_service.delete_documents_by_sources(["doc1.pdf", "doc3.pdf"])

    assert deleted_count == 2
    document_service.vector_store.delete.assert_called_once_with(ids=["id1", "id3"])


def test_delete_documents_by_sources_no_matches(document_service):
    """Test deletion when no documents match the sources."""
    document_service.vector_store.get.return_value = {
        "ids": ["id1"],
        "metadatas": [{"source": "doc1.pdf"}]
    }

    deleted_count = document_service.delete_documents_by_sources(["nonexistent.pdf"])

    assert deleted_count is None
    document_service.vector_store.delete.assert_not_called()


def test_delete_documents_by_sources_empty_store(document_service):
    """Test deletion when vector store is empty."""
    document_service.vector_store.get.return_value = None

    deleted_count = document_service.delete_documents_by_sources(["doc1.pdf"])

    assert deleted_count is None
    document_service.vector_store.delete.assert_not_called()


# Blob storage tests
def test_list_blobs_no_client(document_service):
    """Test listing blobs when blob client is not initialized."""
    document_service.blob_service_client = None

    result = document_service.list_blobs()

    assert result == []


def test_list_blobs_success(document_service):
    """Test successful blob listing."""
    mock_container_client = document_service.blob_service_client.get_container_client.return_value
    mock_blob = MagicMock()
    mock_blob.name = "test.pdf"
    mock_blob.size = 1024
    mock_blob.last_modified = "2025-01-01"
    mock_blob.content_settings.content_type = "application/pdf"
    mock_container_client.list_blobs.return_value = [mock_blob]

    result = document_service.list_blobs()

    assert len(result) == 1
    assert result[0]["name"] == "test.pdf"
    assert result[0]["size"] == 1024
    assert result[0]["content_type"] == "application/pdf"


def test_list_blobs_with_prefix(document_service):
    """Test listing blobs with prefix filter."""
    mock_container_client = document_service.blob_service_client.get_container_client.return_value
    
    document_service.list_blobs(prefix="documents/")
    
    mock_container_client.list_blobs.assert_called_once_with(name_starts_with="documents/")


def test_list_blobs_error(document_service):
    """Test error handling when listing blobs fails."""
    document_service.blob_service_client.get_container_client.side_effect = Exception("Blob error")

    result = document_service.list_blobs()

    assert result == []


def test_download_blob_to_temp_no_client(document_service):
    """Test downloading blob when client is not initialized."""
    document_service.blob_service_client = None

    with pytest.raises(ValueError, match="Azure Blob Storage client not initialized"):
        document_service.download_blob_to_temp("test.pdf")


@patch('builtins.open', new_callable=mock_open)
@patch('tempfile.gettempdir')
def test_download_blob_to_temp_success(mock_gettempdir, mock_file_open, document_service):
    """Test successful blob download."""
    mock_gettempdir.return_value = "/tmp"
    mock_blob_client = document_service.blob_service_client.get_blob_client.return_value
    mock_blob_client.download_blob.return_value.readall.return_value = b"fake content"

    result = document_service.download_blob_to_temp("test.pdf")

    assert result == "/tmp/test.pdf"
    mock_file_open.assert_called_once_with("/tmp/test.pdf", "wb")
    mock_blob_client.download_blob.assert_called_once()


def test_download_blob_to_temp_error(document_service):
    """Test error handling when blob download fails."""
    document_service.blob_service_client.get_blob_client.side_effect = Exception("Download error")

    with pytest.raises(Exception, match="Download error"):
        document_service.download_blob_to_temp("test.pdf")


@patch('app.services.document_service.DocumentProcessingService.download_blob_to_temp')
@patch('app.services.document_service.DocumentProcessingService.process_and_add_document')
@patch('os.unlink')
def test_process_blob_success(mock_unlink, mock_process_and_add, mock_download, document_service):
    """Test successful blob processing."""
    mock_download.return_value = "/tmp/test.pdf"

    document_service.process_blob("test.pdf")

    mock_download.assert_called_once_with("test.pdf")
    mock_process_and_add.assert_called_once_with("/tmp/test.pdf")
    mock_unlink.assert_called_once_with("/tmp/test.pdf")


@patch('app.services.document_service.DocumentProcessingService.download_blob_to_temp')
@patch('app.services.document_service.DocumentProcessingService.process_and_add_document')
@patch('os.unlink')
@patch('os.path.exists')
def test_process_blob_error_cleanup(mock_exists, mock_unlink, mock_process_and_add, mock_download, document_service):
    """Test blob processing error with file cleanup."""
    mock_download.return_value = "/tmp/test.pdf"
    mock_process_and_add.side_effect = Exception("Processing error")
    mock_exists.return_value = True

    with pytest.raises(Exception, match="Processing error"):
        document_service.process_blob("test.pdf")

    mock_unlink.assert_called_with("/tmp/test.pdf")


@patch('app.services.document_service.DocumentProcessingService.list_blobs')
@patch('app.services.document_service.DocumentProcessingService.process_blob')
def test_process_all_blobs_success(mock_process_blob, mock_list_blobs, document_service):
    """Test processing all blobs successfully."""
    mock_list_blobs.return_value = [
        {"name": "doc1.pdf"},
        {"name": "doc2.docx"},
        {"name": "image.jpg"},
        {"name": "readme.txt"}  # Should be skipped
    ]

    result = document_service.process_all_blobs()

    # Should only process supported file types
    assert mock_process_blob.call_count == 3
    mock_process_blob.assert_any_call("doc1.pdf")
    mock_process_blob.assert_any_call("doc2.docx")
    mock_process_blob.assert_any_call("image.jpg")

    assert result["total_processed"] == 3
    assert result["total_failed"] == 0
    assert "doc1.pdf" in result["processed"]
    assert "doc2.docx" in result["processed"]
    assert "image.jpg" in result["processed"]


@patch('app.services.document_service.DocumentProcessingService.list_blobs')
@patch('app.services.document_service.DocumentProcessingService.process_blob')
def test_process_all_blobs_with_failures(mock_process_blob, mock_list_blobs, document_service):
    """Test processing all blobs with some failures."""
    mock_list_blobs.return_value = [
        {"name": "doc1.pdf"},
        {"name": "doc2.pdf"}
    ]
    
    def process_side_effect(blob_name):
        if blob_name == "doc2.pdf":
            raise Exception("Processing failed")
    
    mock_process_blob.side_effect = process_side_effect

    result = document_service.process_all_blobs()

    assert result["total_processed"] == 1
    assert result["total_failed"] == 1
    assert "doc1.pdf" in result["processed"]
    assert len(result["failed"]) == 1
    assert result["failed"][0]["name"] == "doc2.pdf"
    assert "Processing failed" in result["failed"][0]["error"]


@patch('app.services.document_service.DocumentProcessingService.process_and_add_document')
@patch('app.services.document_service.Path')
def test_process_directory_recursive(mock_path_class, mock_process_and_add, document_service):
    """Test processing directory recursively."""
    # Mock the directory Path object
    mock_directory = MagicMock()
    mock_path_class.return_value = mock_directory
    
    # Mock file Path objects with proper is_file() and suffix attributes
    mock_file1 = MagicMock()
    mock_file1.is_file.return_value = True
    mock_file1.suffix.lower.return_value = ".pdf"
    mock_file1.__str__ = MagicMock(return_value="/path/doc1.pdf")
    
    mock_file2 = MagicMock()
    mock_file2.is_file.return_value = True
    mock_file2.suffix.lower.return_value = ".docx"
    mock_file2.__str__ = MagicMock(return_value="/path/subdir/doc2.docx")
    
    mock_directory.glob.return_value = [mock_file1, mock_file2]

    document_service.process_directory("/path", recursive=True)

    mock_path_class.assert_called_once_with("/path")
    mock_directory.glob.assert_called_once_with("**/*")
    assert mock_process_and_add.call_count == 2
    mock_process_and_add.assert_any_call("/path/doc1.pdf")
    mock_process_and_add.assert_any_call("/path/subdir/doc2.docx")


@patch('app.services.document_service.DocumentProcessingService.process_and_add_document')
@patch('app.services.document_service.Path')
def test_process_directory_non_recursive(mock_path_class, mock_process_and_add, document_service):
    """Test processing directory non-recursively."""
    # Mock the directory Path object
    mock_directory = MagicMock()
    mock_path_class.return_value = mock_directory
    
    # Mock file Path object
    mock_file1 = MagicMock()
    mock_file1.is_file.return_value = True
    mock_file1.suffix.lower.return_value = ".pdf"
    mock_file1.__str__ = MagicMock(return_value="/path/doc1.pdf")
    
    mock_directory.glob.return_value = [mock_file1]

    document_service.process_directory("/path", recursive=False)

    mock_path_class.assert_called_once_with("/path")
    mock_directory.glob.assert_called_once_with("*")
    mock_process_and_add.assert_called_once_with("/path/doc1.pdf")


@patch('app.services.document_service.DocumentProcessingService.process_and_add_document')
@patch('app.services.document_service.Path')
def test_process_directory_with_errors(mock_path_class, mock_process_and_add, document_service):
    """Test processing directory with some file processing errors."""
    # Mock the directory Path object
    mock_directory = MagicMock()
    mock_path_class.return_value = mock_directory
    
    # Mock file Path objects
    mock_file1 = MagicMock()
    mock_file1.is_file.return_value = True
    mock_file1.suffix.lower.return_value = ".pdf"
    mock_file1.__str__ = MagicMock(return_value="/path/doc1.pdf")
    
    mock_file2 = MagicMock()
    mock_file2.is_file.return_value = True
    mock_file2.suffix.lower.return_value = ".pdf"
    mock_file2.__str__ = MagicMock(return_value="/path/doc2.pdf")
    
    mock_directory.glob.return_value = [mock_file1, mock_file2]
    
    def process_side_effect(file_path):
        if "doc2.pdf" in file_path:
            raise Exception("Processing failed")
    
    mock_process_and_add.side_effect = process_side_effect

    # Should not raise exception, just log errors
    document_service.process_directory("/path")

    mock_path_class.assert_called_once_with("/path")
    assert mock_process_and_add.call_count == 2
