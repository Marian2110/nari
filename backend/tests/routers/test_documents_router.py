import pytest
from fastapi.testclient import TestClient

from main import app


# Test files are now saved properly in data/temp_documents in production
# and mocked in tests, so no cleanup needed

client = TestClient(app)


# Mock dependencies to avoid actual ChromaDB and Azure connections during tests
@pytest.fixture(autouse=True)
def mock_dependencies(mocker):
    """Mock external dependencies for all tests"""
    mocker.patch('app.services.document_service.chromadb.HttpClient')
    mocker.patch('app.services.document_service.BlobServiceClient')
    mocker.patch('app.services.document_service.AzureOpenAIEmbeddingsCustom')
    mocker.patch('app.services.blob_sync_service.BlobSyncService')


def test_upload_document_success(mocker):
    """Test successful single document upload"""
    mock_process_and_add = mocker.patch(
        'app.services.document_service.DocumentProcessingService.process_and_add_document')
    mocker.patch('os.makedirs')
    mocker.patch('builtins.open', mocker.mock_open())
    mock_remove = mocker.patch('os.remove')

    response = client.post(
        "/api/v1/documents/upload",
        files={"file": ("test.docx", b"fake-content",
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}
    )

    assert response.status_code == 200
    assert "processed and added to the vector store" in response.json().get("message")
    mock_process_and_add.assert_called_once_with("data/temp_documents/test.docx")
    mock_remove.assert_called_once_with("data/temp_documents/test.docx")


def test_upload_document_processing_error(mocker):
    """Test document upload with processing error"""
    mocker.patch(
        'app.services.document_service.DocumentProcessingService.process_and_add_document',
        side_effect=Exception("Processing failed")
    )
    mocker.patch('os.makedirs')
    mocker.patch('builtins.open', mocker.mock_open())
    mock_remove = mocker.patch('os.remove')
    mocker.patch('os.path.exists', return_value=True)

    response = client.post(
        "/api/v1/documents/upload",
        files={"file": ("test.docx", b"fake-content",
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}
    )

    assert response.status_code == 500
    assert "Error processing document" in response.json().get("detail")
    mock_remove.assert_called_with("data/temp_documents/test.docx")  # Cleanup should happen


def test_upload_batch_documents_success(mocker):
    """Test successful batch document upload"""
    mock_process_and_add = mocker.patch(
        'app.services.document_service.DocumentProcessingService.process_and_add_document')
    mocker.patch('os.makedirs')
    mocker.patch('builtins.open', mocker.mock_open())
    mocker.patch('os.remove')

    response = client.post(
        "/api/v1/documents/upload-batch",
        files=[
            ("files", ("test1.docx", b"fake-content",
                       "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
            ("files", ("test2.docx", b"fake-content-2",
                       "application/vnd.openxmlformats-officedocument.wordprocessingml.document"))
        ]
    )

    assert response.status_code == 200
    result = response.json()
    assert result.get("total_processed") == 2
    assert "test1.docx" in result.get("processed")
    assert "test2.docx" in result.get("processed")
    assert len(result.get("failed")) == 0
    assert mock_process_and_add.call_count == 2


def test_upload_batch_documents_partial_failure(mocker):
    """Test batch upload with some documents failing"""

    def mock_process_side_effect(filename):
        if "fail" in filename:
            raise Exception("Processing failed")
        return None

    mocker.patch(
        'app.services.document_service.DocumentProcessingService.process_and_add_document',
        side_effect=mock_process_side_effect
    )
    mocker.patch('os.makedirs')
    mocker.patch('builtins.open', mocker.mock_open())
    mocker.patch('os.remove')
    mocker.patch('os.path.exists', return_value=True)

    response = client.post(
        "/api/v1/documents/upload-batch",
        files=[
            ("files", ("success.docx", b"fake-content",
                       "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
            ("files", ("fail.docx", b"fake-content-2",
                       "application/vnd.openxmlformats-officedocument.wordprocessingml.document"))
        ]
    )

    assert response.status_code == 200
    result = response.json()
    assert result.get("total_processed") == 1
    assert result.get("total_failed") == 1
    assert "success.docx" in result.get("processed")
    assert len(result.get("failed")) == 1
    assert result.get("failed")[0]["file"] == "fail.docx"


def test_search_documents_success(mocker):
    """Test successful document search"""
    mock_similarity_search = mocker.patch('app.services.document_service.DocumentProcessingService.similarity_search')
    mock_similarity_search.return_value = [{
        "content": "Document content about artificial intelligence",
        "metadata": {"source": "ai_research.pdf", "file_type": ".pdf"},
        "score": 0.95
    }]

    response = client.get("/api/v1/documents/search", params={"query": "artificial intelligence", "limit": 1})

    assert response.status_code == 200
    results = response.json().get("results")
    assert len(results) == 1
    assert results[0]["content"] == "Document content about artificial intelligence"
    assert results[0]["score"] == 0.95
    mock_similarity_search.assert_called_once_with("artificial intelligence", k=1)


def test_search_documents_with_default_limit(mocker):
    """Test document search with default limit"""
    mock_similarity_search = mocker.patch('app.services.document_service.DocumentProcessingService.similarity_search')
    mock_similarity_search.return_value = []

    response = client.get("/api/v1/documents/search", params={"query": "test query"})

    assert response.status_code == 200
    mock_similarity_search.assert_called_once_with("test query", k=5)  # Default limit


def test_search_documents_error(mocker):
    """Test document search with error"""
    mock_similarity_search = mocker.patch(
        'app.services.document_service.DocumentProcessingService.similarity_search',
        side_effect=Exception("Search failed")
    )

    response = client.get("/api/v1/documents/search", params={"query": "test query"})

    assert response.status_code == 500
    assert "Error searching documents" in response.json().get("detail")


def test_list_documents_success(mocker):
    """Test successful document listing"""
    mock_list_all_documents = mocker.patch('app.services.document_service.DocumentProcessingService.list_all_documents')
    mock_list_all_documents.return_value = [
        {
            "source": "research_paper.pdf",
            "file_type": ".pdf",
            "chunk_count": 5,
            "metadata": {"source": "research_paper.pdf", "file_type": ".pdf"}
        },
        {
            "source": "presentation.docx",
            "file_type": ".docx",
            "chunk_count": 3,
            "metadata": {"source": "presentation.docx", "file_type": ".docx"}
        }
    ]

    response = client.get("/api/v1/documents/list")

    assert response.status_code == 200
    documents = response.json().get("documents")
    assert len(documents) == 2
    assert documents[0]["source"] == "research_paper.pdf"
    assert documents[0]["chunk_count"] == 5
    assert documents[1]["source"] == "presentation.docx"
    assert documents[1]["chunk_count"] == 3


def test_list_documents_empty(mocker):
    """Test document listing when no documents exist"""
    mock_list_all_documents = mocker.patch('app.services.document_service.DocumentProcessingService.list_all_documents')
    mock_list_all_documents.return_value = []

    response = client.get("/api/v1/documents/list")

    assert response.status_code == 200
    documents = response.json().get("documents")
    assert len(documents) == 0


def test_list_documents_error(mocker):
    """Test document listing with error"""
    mock_list_all_documents = mocker.patch(
        'app.services.document_service.DocumentProcessingService.list_all_documents',
        side_effect=Exception("Database connection failed")
    )

    response = client.get("/api/v1/documents/list")

    assert response.status_code == 500
    assert "Error listing documents" in response.json().get("detail")


def test_sync_blobs_success(mocker):
    """Test successful blob sync"""
    from app.routers.documents import get_blob_sync_service

    # Create a mock blob service
    mock_blob_service = mocker.MagicMock()
    mock_blob_service.sync_blobs.return_value = {
        "processed": ["doc1.pdf", "doc2.docx"],
        "skipped": [],
        "failed": [],
        "total_processed": 2,
        "total_skipped": 0,
        "total_failed": 0
    }

    # Override the dependency
    app.dependency_overrides[get_blob_sync_service] = lambda: mock_blob_service

    try:
        response = client.post("/api/v1/documents/sync-blobs")

        assert response.status_code == 200
        result = response.json()
        assert result["total_processed"] == 2
        assert "doc1.pdf" in result["processed"]
        assert "doc2.docx" in result["processed"]
    finally:
        # Clean up the override
        app.dependency_overrides.clear()


def test_sync_blobs_error(mocker):
    """Test blob sync with error"""
    from app.routers.documents import get_blob_sync_service

    # Create a mock blob service that raises an exception
    mock_blob_service = mocker.MagicMock()
    mock_blob_service.sync_blobs.side_effect = Exception("Blob sync failed")

    # Override the dependency
    app.dependency_overrides[get_blob_sync_service] = lambda: mock_blob_service

    try:
        response = client.post("/api/v1/documents/sync-blobs")

        assert response.status_code == 500
        assert "Blob sync failed" in response.json().get("detail")
    finally:
        # Clean up the override
        app.dependency_overrides.clear()
