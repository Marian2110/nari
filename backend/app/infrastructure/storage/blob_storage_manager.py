"""
Blob Storage Manager for Azure Blob Storage operations.
Provides list/upload/download/delete and SAS generation utilities.
"""
import logging
import os
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any

from azure.storage.blob import BlobServiceClient, generate_blob_sas, BlobSasPermissions

logger = logging.getLogger(__name__)


class BlobStorageError(Exception):
    """Exception for blob storage related errors"""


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

    def upload_blob(self, file_path: str, blob_name: str = None) -> bool:
        """Upload a file to blob storage"""
        if not self.is_available():
            logger.error("Azure Blob Storage client not initialized")
            return False

        file_path = Path(file_path)
        if not file_path.exists():
            logger.error(f"File does not exist: {file_path}")
            return False

        if blob_name is None:
            blob_name = file_path.name

        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=blob_name
            )

            with open(file_path, "rb") as data:
                blob_client.upload_blob(data, overwrite=True)

            logger.info(f"Successfully uploaded {file_path.name} to blob storage as '{blob_name}'")
            return True

        except Exception as e:
            logger.error(f"Failed to upload {file_path.name} to blob storage: {e}")
            return False

    def download_to_temp(self, blob_name: str) -> str:
        """Download a blob to a temporary file"""
        if not self.is_available():
            raise BlobStorageError("Azure Blob Storage client not initialized")

        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=blob_name
            )

            tmp_dir = tempfile.gettempdir()
            tmp_path = os.path.join(tmp_dir, blob_name)
            os.makedirs(os.path.dirname(tmp_path), exist_ok=True)

            with open(tmp_path, "wb") as file:
                download_stream = blob_client.download_blob()
                file.write(download_stream.readall())

            logger.info(f"Downloaded blob {blob_name} to {tmp_path}")
            return tmp_path

        except Exception as e:
            logger.error(f"Error downloading blob {blob_name}: {e}")
            raise

    def download_blob_to_file(self, blob_name: str, file_path: str) -> bool:
        """Download a blob to a specific file path"""
        if not self.is_available():
            logger.error("Azure Blob Storage client not initialized")
            return False

        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=blob_name
            )

            os.makedirs(os.path.dirname(file_path), exist_ok=True)

            with open(file_path, "wb") as file:
                download_stream = blob_client.download_blob()
                file.write(download_stream.readall())

            logger.info(f"Downloaded blob {blob_name} to {file_path}")
            return True

        except Exception as e:
            logger.error(f"Error downloading blob {blob_name} to {file_path}: {e}")
            return False

    def delete_blob(self, blob_name: str) -> bool:
        """Delete a blob from storage"""
        if not self.is_available():
            logger.error("Azure Blob Storage client not initialized")
            return False

        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=blob_name
            )

            blob_client.delete_blob()
            logger.info(f"Successfully deleted blob '{blob_name}'")
            return True

        except Exception as e:
            error_str = str(e).lower()
            if "blobnotfound" in error_str or "does not exist" in error_str:
                logger.debug(f"Blob '{blob_name}' not found for deletion (already deleted or never existed)")
            else:
                logger.error(f"Failed to delete blob '{blob_name}': {e}")
            return False

    def generate_sas_url(self, blob_name: str, permissions: str = "r", expiry_hours: int = 24) -> str:
        """Generate SAS URL for blob access"""
        if not self.is_available():
            raise BlobStorageError("Azure Blob Storage client not initialized")

        try:
            sas_permissions = BlobSasPermissions.from_string(permissions)
            expiry = datetime.utcnow() + timedelta(hours=expiry_hours)

            account_key = self._extract_account_key()
            if not account_key:
                raise ValueError("Could not extract account key from connection string")

            sas_token = generate_blob_sas(
                account_name=self.blob_service_client.account_name,
                container_name=self.container_name,
                blob_name=blob_name,
                account_key=account_key,
                permission=sas_permissions,
                expiry=expiry,
                start=datetime.utcnow() - timedelta(minutes=5),
                version="2019-12-12",
                protocol="https"
            )

            base_url = self.blob_service_client.url.rstrip('/')
            return f"{base_url}/{self.container_name}/{blob_name}?{sas_token}"

        except Exception as e:
            logger.error(f"Failed to generate SAS URL for blob {blob_name}: {e}")
            raise

    def _extract_account_key(self) -> str:
        """Extract account key from connection string or credential"""
        try:
            credential = self.blob_service_client.credential
            if hasattr(credential, 'account_key'):
                return credential.account_key
            else:
                # Best-effort parse from connection string env (may be masked in prod)
                return ""
        except Exception as e:
            logger.error(f"Failed to extract account key: {e}")
            raise
