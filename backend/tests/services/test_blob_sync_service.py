from unittest.mock import MagicMock, call

import pytest

from app.services.blob_sync_service import BlobSyncService
from app.services.document_processing_service import DocumentProcessingService


@pytest.fixture
def mock_document_service():
    """Fixture for a mocked DocumentProcessingService."""
    service = MagicMock(spec=DocumentProcessingService)
    service.vector_store = MagicMock()
    service.list_blobs = MagicMock()
    service.process_blob = MagicMock()
    return service


@pytest.fixture
def blob_sync_service(mock_document_service):
    """Fixture for BlobSyncService with a mocked document_service."""
    return BlobSyncService(document_service=mock_document_service)


def test_get_processed_blobs_success(blob_sync_service, mock_document_service):
    """Test retrieving processed blobs successfully."""
    # Arrange
    mock_document_service.vector_store.get.return_value = {
        'metadatas': [{'source': 'blob1.pdf'}, {'source': 'blob2.docx'}]
    }

    # Act
    processed_blobs = blob_sync_service.get_processed_blobs()

    # Assert
    assert processed_blobs == {'blob1.pdf', 'blob2.docx'}


def test_get_processed_blobs_no_metadata(blob_sync_service, mock_document_service):
    """Test retrieving processed blobs when there is no metadata."""
    # Arrange
    mock_document_service.vector_store.get.return_value = {'metadatas': []}

    # Act
    processed_blobs = blob_sync_service.get_processed_blobs()

    # Assert
    assert processed_blobs == set()


def test_get_processed_blobs_error(blob_sync_service, mock_document_service):
    """Test error handling when retrieving processed blobs."""
    # Arrange
    mock_document_service.vector_store.get.side_effect = Exception("DB error")

    # Act
    processed_blobs = blob_sync_service.get_processed_blobs()

    # Assert
    assert processed_blobs == set()


def test_sync_blobs_new_and_existing(blob_sync_service, mock_document_service):
    """Test syncing when there are new, existing, and failed blobs."""
    # Arrange
    mock_document_service.list_blobs.return_value = [
        {'name': 'processed_blob.pdf'},
        {'name': 'new_blob.pdf'},
        {'name': 'failed_blob.docx'}
    ]
    # Mock get_processed_blobs to return a set of already processed blobs
    blob_sync_service.get_processed_blobs = MagicMock(return_value={'processed_blob.pdf'})

    # Make one of the processing calls fail
    mock_document_service.process_blob.side_effect = [
        None,  # Successful processing for new_blob.pdf
        Exception("Processing failed")  # Failed processing for failed_blob.docx
    ]

    # Act
    result = blob_sync_service.sync_blobs()

    # Assert
    mock_document_service.list_blobs.assert_called_once_with(None)
    blob_sync_service.get_processed_blobs.assert_called_once()

    # Check that process_blob was called for the correct files
    assert mock_document_service.process_blob.call_count == 2
    mock_document_service.process_blob.assert_has_calls([
        call('new_blob.pdf'),
        call('failed_blob.docx')
    ], any_order=True)

    # Check the results dictionary
    assert result['processed'] == ['new_blob.pdf']
    assert result['skipped'] == ['processed_blob.pdf']
    assert len(result['failed']) == 1
    assert result['failed'][0]['name'] == 'failed_blob.docx'
    assert "Processing failed" in result['failed'][0]['error']
    assert result['total_processed'] == 1
    assert result['total_skipped'] == 1
    assert result['total_failed'] == 1


def test_sync_blobs_no_new_blobs(blob_sync_service, mock_document_service):
    """Test syncing when there are no new blobs to process."""
    # Arrange
    mock_document_service.list_blobs.return_value = [{'name': 'blob1.pdf'}]
    blob_sync_service.get_processed_blobs = MagicMock(return_value={'blob1.pdf'})

    # Act
    result = blob_sync_service.sync_blobs()

    # Assert
    mock_document_service.process_blob.assert_not_called()
    assert result['total_processed'] == 0
    assert result['total_skipped'] == 1
    assert result['total_failed'] == 0
