"""
Service for synchronising documents between Blob Storage and Vector Store
"""
import logging
from typing import Dict, Any, Set

from app.application.services.document_processing_service import DocumentProcessingService

logger = logging.getLogger(__name__)


class BlobSyncService:
    """Service for ensuring blob documents are synchronised with the vector store"""

    def __init__(self, document_service: DocumentProcessingService):
        """Initialize the blob sync service

        Args:
            document_service: DocumentProcessingService instance
        """
        self.document_service = document_service

    def get_processed_blobs(self) -> Set[str]:
        """Get a set of blob names that have already been processed

        Returns:
            Set of processed blob names
        """
        logger.debug(f"🔄 Retrieving processed blobs from vector store")
        processed_blobs = set()

        try:
            results = self.document_service.vector_store.get()

            if results and 'metadatas' in results and results['metadatas']:
                for metadata in results['metadatas']:
                    if metadata and 'source' in metadata:
                        processed_blobs.add(metadata['source'])
                        
            logger.debug(f"🔄 Found {len(processed_blobs)} already processed documents in vector store")
        except Exception as e:
            logger.error(f"❌ Error getting processed blobs: {str(e)}")

        return processed_blobs

    def sync_blobs(self, prefix: str = None) -> Dict[str, Any]:
        """Synchronize blobs from storage to vector store

        Args:
            prefix: Optional prefix to filter blobs

        Returns:
            Dictionary with synchronisation results
        """
        logger.info(f"🔄 Starting blob synchronization with prefix: '{prefix or 'None'}'")
        
        all_blobs = self.document_service.list_blobs(prefix)
        logger.info(f"🔄 Found {len(all_blobs)} total blobs in storage")

        processed_blobs = self.get_processed_blobs()

        blobs_to_process = []
        for blob_info in all_blobs:
            blob_name = blob_info["name"]
            if blob_name not in processed_blobs and blob_name.split('/')[-1] not in processed_blobs:
                blobs_to_process.append(blob_name)
                
        logger.info(f"🔄 Identified {len(blobs_to_process)} new blobs to process (skipping {len(processed_blobs)} already processed)")

        processed = []
        failed = []

        for i, blob_name in enumerate(blobs_to_process, 1):
            try:
                logger.info(f"🔄 Processing blob {i}/{len(blobs_to_process)}: '{blob_name}'")
                self.document_service.process_blob(blob_name)
                processed.append(blob_name)
                logger.info(f"✅ Successfully processed blob {i}/{len(blobs_to_process)}: '{blob_name}'")
            except Exception as e:
                logger.error(f"❌ Failed to process blob {i}/{len(blobs_to_process)} '{blob_name}': {str(e)}")
                failed.append({"name": blob_name, "error": str(e)})
                
        logger.info(f"🔄 Synchronization completed: {len(processed)} processed, {len(failed)} failed, {len(processed_blobs)} skipped")

        return {
            "new_documents": len(processed),
            "updated_documents": 0,  # We don't currently handle updates
            "total_documents": len(processed_blobs) + len(processed),
            "processed": processed,
            "skipped": list(processed_blobs),
            "failed": failed,
            "total_processed": len(processed),
            "total_skipped": len(processed_blobs),
            "total_failed": len(failed)
        }
