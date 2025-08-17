"""
Azure Blob Storage Service - Single responsibility for blob storage operations
"""

import logging
import os
import tempfile
from pathlib import Path
from typing import List, Dict, Any, Optional

from azure.storage.blob import BlobServiceClient

from app.application.interfaces.document_processing import IBlobStorageService
from app.core.config import settings

logger = logging.getLogger(__name__)


class AzureBlobStorageService(IBlobStorageService):
    """
    Azure Blob Storage service for file operations.
    
    Single Responsibility: Handle Azure Blob Storage operations only.
    No dependencies on document processing or embedding services.
    """
    
    def __init__(self, 
                 connection_string: str = None,
                 container_name: str = None):
        """
        Initialize Azure Blob Storage service.
        
        Args:
            connection_string: Azure Storage connection string
            container_name: Container name for blob storage
        """
        self.container_name = container_name or settings.AZURE_STORAGE_CONTAINER_NAME
        self.blob_service_client = None
        
        connection_string = connection_string or settings.AZURE_STORAGE_CONNECTION_STRING
        
        if connection_string:
            try:
                self.blob_service_client = BlobServiceClient.from_connection_string(connection_string)
                logger.info(f"✅ AzureBlobStorageService initialized (container: {self.container_name})")
            except Exception as e:
                logger.error(f"❌ Failed to connect to Azure Blob Storage: {e}")
        else:
            logger.warning("⚠️ Azure Blob Storage connection string not provided")
    
    def is_available(self) -> bool:
        """
        Check if blob storage is available and accessible.
        
        Returns:
            True if blob storage is available
        """
        if not self.blob_service_client:
            return False
        
        try:
            # Try to get container properties to test connection
            container_client = self.blob_service_client.get_container_client(self.container_name)
            container_client.get_container_properties()
            return True
        except Exception as e:
            logger.debug(f"Blob storage availability check failed: {e}")
            return False
    
    def list_blobs(self, prefix: str = None) -> List[Dict[str, Any]]:
        """
        List blobs in the container with optional prefix filter.
        
        Args:
            prefix: Optional prefix to filter blob names
            
        Returns:
            List of blob information dictionaries
        """
        if not self.is_available():
            logger.error("❌ Azure Blob Storage client not available")
            return []
        
        try:
            container_client = self.blob_service_client.get_container_client(self.container_name)
            
            blob_list = []
            for blob in container_client.list_blobs(name_starts_with=prefix):
                blob_info = {
                    "name": blob.name,
                    "size": blob.size,
                    "last_modified": blob.last_modified,
                    "content_type": blob.content_settings.content_type if blob.content_settings else None,
                    "created_on": blob.creation_time,
                    "etag": blob.etag
                }
                blob_list.append(blob_info)
            
            logger.info(f"📁 Listed {len(blob_list)} blobs" + (f" with prefix '{prefix}'" if prefix else ""))
            return blob_list
        
        except Exception as e:
            logger.error(f"❌ Error listing blobs: {e}")
            return []
    
    def upload_blob(self, file_path: str, blob_name: str = None) -> bool:
        """
        Upload a file to blob storage.
        
        Args:
            file_path: Path to the file to upload
            blob_name: Name for the blob (defaults to filename)
            
        Returns:
            True if upload successful, False otherwise
        """
        if not self.is_available():
            logger.error("❌ Azure Blob Storage client not available")
            return False
        
        file_path = Path(file_path)
        if not file_path.exists():
            logger.error(f"❌ File does not exist: {file_path}")
            return False
        
        # Use filename as blob name if not provided
        if blob_name is None:
            blob_name = file_path.name
        
        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=blob_name
            )
            
            with open(file_path, "rb") as data:
                blob_client.upload_blob(data, overwrite=True)
            
            logger.info(f"✅ Successfully uploaded {file_path.name} to blob storage as '{blob_name}'")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to upload {file_path.name} to blob storage: {e}")
            return False
    
    def download_to_temp(self, blob_name: str) -> str:
        """
        Download a blob to a temporary file.
        
        Args:
            blob_name: Name of the blob to download
            
        Returns:
            Path to the temporary file
            
        Raises:
            ValueError: If blob storage is not available
            Exception: If download fails
        """
        if not self.is_available():
            raise ValueError("Azure Blob Storage client not available")
        
        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=blob_name
            )
            
            # Create temporary file path
            tmp_dir = tempfile.gettempdir()
            tmp_path = os.path.join(tmp_dir, blob_name)
            
            # Ensure directory exists
            Path(tmp_path).parent.mkdir(parents=True, exist_ok=True)
            
            with open(tmp_path, "wb") as file:
                download_stream = blob_client.download_blob()
                file.write(download_stream.readall())
            
            logger.info(f"📥 Downloaded blob '{blob_name}' to {tmp_path}")
            return tmp_path
        
        except Exception as e:
            logger.error(f"❌ Error downloading blob '{blob_name}': {e}")
            raise
    
    def delete_blob(self, blob_name: str) -> bool:
        """
        Delete a blob from storage.
        
        Args:
            blob_name: Name of the blob to delete
            
        Returns:
            True if deletion successful, False otherwise
        """
        if not self.is_available():
            logger.error("❌ Azure Blob Storage client not available")
            return False
        
        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=blob_name
            )
            
            blob_client.delete_blob()
            logger.info(f"🗑️ Successfully deleted blob '{blob_name}'")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to delete blob '{blob_name}': {e}")
            return False
    
    def blob_exists(self, blob_name: str) -> bool:
        """
        Check if a blob exists in storage.
        
        Args:
            blob_name: Name of the blob to check
            
        Returns:
            True if blob exists, False otherwise
        """
        if not self.is_available():
            return False
        
        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=blob_name
            )
            
            return blob_client.exists()
            
        except Exception as e:
            logger.debug(f"Error checking blob existence '{blob_name}': {e}")
            return False
    
    def get_blob_info(self, blob_name: str) -> Optional[Dict[str, Any]]:
        """
        Get information about a specific blob.
        
        Args:
            blob_name: Name of the blob
            
        Returns:
            Dictionary with blob information or None if not found
        """
        if not self.is_available():
            return None
        
        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=blob_name
            )
            
            properties = blob_client.get_blob_properties()
            
            return {
                "name": blob_name,
                "size": properties.size,
                "last_modified": properties.last_modified,
                "content_type": properties.content_settings.content_type if properties.content_settings else None,
                "created_on": properties.creation_time,
                "etag": properties.etag
            }
            
        except Exception as e:
            logger.debug(f"Error getting blob info '{blob_name}': {e}")
            return None
    
    def get_container_info(self) -> Dict[str, Any]:
        """
        Get information about the container.
        
        Returns:
            Dictionary with container information
        """
        return {
            "container_name": self.container_name,
            "is_available": self.is_available(),
            "service_initialized": self.blob_service_client is not None
        }
