"""
Document Translation Integration Service
Coordinates Azure Document Translation with existing document processing workflow
"""

import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple

from app.core.config import settings
from app.infrastructure.translation.azure_document_translator import (
    AzureDocumentTranslator,
    DocumentTranslationResult,
    TranslationStatus
)

logger = logging.getLogger(__name__)


@dataclass
class DocumentTranslationConfig:
    """Configuration for document translation workflow"""
    enabled: bool = True
    target_language: str = "en"  # Changed default from "ro" to "en" based on analysis
    auto_detect_source: bool = True
    source_language_override: Optional[str] = None
    translate_image_text: bool = False  # Requires Azure AI Foundry
    use_temp_containers: bool = True
    cleanup_after_processing: bool = True
    translation_timeout: int = 1800  # 30 minutes
    supported_formats: List[str] = None


class DocumentTranslationService:
    """
    Service that integrates Azure Document Translation into the document processing workflow
    
    Workflow:
    1. Upload document → 2. Translate (if needed) → 3. Process with Docling → 4. Embed → 5. Store
    """

    def __init__(self,
                 blob_storage_service=None,
                 config: DocumentTranslationConfig = None):
        """
        Initialize Document Translation Service
        
        Args:
            blob_storage_service: Azure Blob Storage service for SAS token generation
            config: Translation configuration
        """
        self.blob_storage = blob_storage_service
        self.config = config or DocumentTranslationConfig()

        # Initialize Azure Document Translator if translation is enabled
        self.translator = None
        if self.config.enabled and self._is_translator_configured():
            self.translator = AzureDocumentTranslator(
                translator_key=settings.AZURE_TRANSLATOR_KEY,
                translator_endpoint=settings.AZURE_TRANSLATOR_ENDPOINT,
                translator_region=settings.AZURE_TRANSLATOR_REGION,
                target_language=self.config.target_language
            )
            logger.info("Document Translation Service initialized and enabled")
        else:
            logger.warning("Document Translation Service disabled - missing configuration")

        # Set supported formats
        if not self.config.supported_formats:
            self.config.supported_formats = self._get_default_supported_formats()

    def _is_translator_configured(self) -> bool:
        """Check if Azure Translator is properly configured"""
        # Check basic configuration
        basic_config = all([
            settings.AZURE_TRANSLATOR_KEY,
            settings.AZURE_TRANSLATOR_ENDPOINT,
            settings.AZURE_TRANSLATOR_REGION
        ])

        if not basic_config:
            return False

        # Check if endpoint supports Document Translation (custom endpoint required)
        endpoint = settings.AZURE_TRANSLATOR_ENDPOINT.lower()
        if "api.cognitive.microsofttranslator.com" in endpoint:
            logger.warning(
                "Document Translation requires a custom Translator resource endpoint, not the global endpoint")
            logger.warning("Expected format: https://YOUR-TRANSLATOR-RESOURCE.cognitiveservices.azure.com/")
            logger.warning("Or regional endpoint: https://REGION.api.cognitive.microsoft.com/")
            logger.warning("Current endpoint: %s", settings.AZURE_TRANSLATOR_ENDPOINT)
            return False

        # Accept both cognitiveservices.azure.com and cognitive.microsoft.com endpoints
        if ("cognitiveservices.azure.com" in endpoint or
                ("cognitive.microsoft.com" in endpoint and "api.cognitive.microsofttranslator.com" not in endpoint)):
            return True

        logger.warning("Unknown endpoint format for Document Translation: %s", settings.AZURE_TRANSLATOR_ENDPOINT)
        return False

    def _get_default_supported_formats(self) -> List[str]:
        """Get default supported formats for translation"""
        return ['.pdf', '.docx', '.doc', '.xlsx', '.xls', '.pptx', '.ppt', '.html', '.txt']

    async def should_translate_document(self,
                                        file_path: str,
                                        detected_language: Optional[str] = None) -> Tuple[bool, str]:
        """
        Determine if a document should be translated
        
        Args:
            file_path: Path to the document file
            detected_language: Detected language from language detection service
            
        Returns:
            Tuple of (should_translate, reason)
        """
        if not self.config.enabled or not self.translator:
            return False, "Translation service not enabled or configured"

        # Check file format support
        file_ext = Path(file_path).suffix.lower()
        if file_ext not in self.config.supported_formats:
            return False, f"File format {file_ext} not supported for translation"

        # Check if source language override is set
        if self.config.source_language_override:
            source_lang = self.config.source_language_override
        elif detected_language:
            source_lang = detected_language.lower()
        else:
            # Will use auto-detection during translation
            return True, "Auto-detect source language during translation"

        # Check if already in target language
        target_lang = self.config.target_language.lower()
        if source_lang == target_lang:
            return False, f"Document already in target language ({target_lang})"

        # Check for supported language pairs
        supported_source_languages = ['en', 'fr', 'de', 'es', 'it', 'pt', 'nl', 'pl', 'cs', 'hu']
        if source_lang not in supported_source_languages:
            logger.warning(f"Source language '{source_lang}' may not be fully supported")

        return True, f"Translation needed: {source_lang} → {target_lang}"

    async def translate_document_for_processing(self,
                                                original_file_path: str,
                                                detected_language: Optional[str] = None) -> Tuple[
        str, Optional[DocumentTranslationResult]]:
        """
        Translate a document before processing if needed
        
        Args:
            original_file_path: Path to the original document
            detected_language: Detected source language
            
        Returns:
            Tuple of (file_path_to_process, translation_result)
            - file_path_to_process: Path to file for processing (original or translated)
            - translation_result: Translation result if translation was performed
        """
        # Check if translation is needed
        should_translate, reason = await self.should_translate_document(
            original_file_path,
            detected_language
        )

        logger.info(f"Translation decision for '{Path(original_file_path).name}': {reason}")

        if not should_translate:
            return original_file_path, None

        try:
            # Perform document translation
            logger.info(f"Starting document translation: {Path(original_file_path).name}")
            start_time = time.time()

            # Upload original file and get translated version
            translation_result = await self._translate_document_via_blob_storage(
                source_file_path=original_file_path,
                detected_language=detected_language
            )

            processing_time = time.time() - start_time

            if translation_result.status == TranslationStatus.SUCCEEDED:
                logger.info(f"Document translation succeeded in {processing_time:.1f}s: "
                            f"{translation_result.documents_succeeded} documents, "
                            f"{translation_result.total_characters_charged} characters")

                # Download translated document
                translated_file_path = await self._download_translated_document(
                    translation_result,
                    original_file_path
                )

                return translated_file_path, translation_result

            else:
                logger.error(f"Document translation failed: {translation_result.error_message}")
                # Fall back to original document
                return original_file_path, translation_result

        except Exception as e:
            logger.error(f"Translation error: {e}")
            # Fall back to original document
            return original_file_path, None

    async def _translate_document_via_blob_storage(self,
                                                   source_file_path: str,
                                                   detected_language: Optional[
                                                       str] = None) -> DocumentTranslationResult:
        """
        Translate document using Azure Blob Storage for file handling
        
        Args:
            source_file_path: Path to source document
            detected_language: Detected source language
            
        Returns:
            DocumentTranslationResult with translation status
        """
        if not self.blob_storage:
            raise ValueError("Blob storage service not configured for document translation")

        file_name = Path(source_file_path).name
        timestamp = int(time.time())

        # Generate unique blob names
        source_blob_name = f"temp-translation/source/{timestamp}_{file_name}"
        target_blob_name = f"temp-translation/target/{timestamp}_translated_{file_name}"

        try:
            # Step 1: Upload source document to blob storage
            logger.debug(f"Uploading source document to blob: {source_blob_name}")
            upload_success = self.blob_storage.upload_blob(source_file_path, source_blob_name)

            if not upload_success:
                raise Exception("Failed to upload source document to blob storage")

            # Step 2: Generate URLs for translation using Managed Identity
            # With Managed Identity, Azure Translator can access blob storage directly
            # No SAS tokens needed - just simple blob URLs
            source_blob_url = self._generate_managed_identity_url(source_blob_name)
            target_blob_url = self._generate_managed_identity_url(target_blob_name)

            logger.info(f"Generated source URL for Azure Translator (Managed Identity): {source_blob_url}")
            logger.info(f"Generated target URL for Azure Translator (Managed Identity): {target_blob_url}")

            # Step 3: Translate document using Managed Identity
            if self.config.translate_image_text and file_name.lower().endswith('.docx'):
                # Use image text translation (requires AI Foundry)
                translation_result = await self.translator.translate_document_with_image_text(
                    source_document_sas_url=source_blob_url,
                    target_document_sas_url=target_blob_url,
                    source_language=detected_language,
                    target_language=self.config.target_language
                )
            else:
                # Standard document translation with Managed Identity
                translation_result = await self.translator.translate_single_document(
                    source_document_sas_url=source_blob_url,
                    target_document_sas_url=target_blob_url,
                    source_language=detected_language,
                    target_language=self.config.target_language
                )

            # Store blob names for cleanup
            translation_result.source_blob_name = source_blob_name
            translation_result.target_blob_name = target_blob_name

            return translation_result

        except Exception as e:
            logger.error(f"Document translation via blob storage failed: {e}")

            # Cleanup on error
            if self.config.cleanup_after_processing:
                await self._cleanup_temp_blobs([source_blob_name, target_blob_name])

            return DocumentTranslationResult(
                job_id="",
                status=TranslationStatus.FAILED,
                target_language=self.config.target_language,
                error_message=str(e)
            )

    def _generate_managed_identity_url(self, blob_name: str) -> str:
        """
        Generate simple blob URL for Managed Identity access using BlobEndpoint from connection string
        
        With Managed Identity, Azure Translator accesses the same storage account
        but without SAS tokens - just plain URLs.
        
        Args:
            blob_name: Name of the blob (e.g., "temp-translation/source/file.pdf")
            
        Returns:
            Simple blob URL: https://stnaradaprodweu.blob.core.windows.net/container/blob
        """
        from app.core.config import settings

        # Extract BlobEndpoint directly from connection string
        conn_str = settings.AZURE_STORAGE_CONNECTION_STRING
        blob_endpoint = None

        # Parse connection string to find BlobEndpoint
        if "BlobEndpoint=" in conn_str:
            start = conn_str.find("BlobEndpoint=") + len("BlobEndpoint=")
            end = conn_str.find(";", start)
            if end == -1:  # If it's the last parameter
                end = len(conn_str)
            blob_endpoint = conn_str[start:end].rstrip('/')  # Remove trailing slash

        if not blob_endpoint:
            raise ValueError("Could not find BlobEndpoint in connection string")

        # Get container name
        container_name = settings.AZURE_STORAGE_CONTAINER_NAME

        # Construct simple blob URL (no SAS tokens for Managed Identity)
        blob_url = f"{blob_endpoint}/{container_name}/{blob_name}"

        logger.debug(f"Generated Managed Identity URL: {blob_url}")
        return blob_url

    def _generate_sas_url(self, blob_name: str, permissions: str = "r") -> str:
        """
        Generate SAS URL for blob access
        
        Args:
            blob_name: Name of the blob
            permissions: SAS permissions (r=read, w=write, l=list)
            
        Returns:
            SAS URL for blob access
        """
        # Check if blob_storage is a DocumentProcessingService with get_blob_storage_manager method
        if hasattr(self.blob_storage, 'get_blob_storage_manager'):
            blob_manager = self.blob_storage.get_blob_storage_manager()
            return blob_manager.generate_sas_url(blob_name, permissions=permissions)
        # Use direct blob storage service to generate SAS URL
        elif hasattr(self.blob_storage, 'generate_sas_url'):
            return self.blob_storage.generate_sas_url(blob_name, permissions)
        else:
            # This shouldn't happen with the current setup
            raise ValueError("Blob storage service does not support SAS URL generation")

    async def _download_translated_document(self,
                                            translation_result: DocumentTranslationResult,
                                            original_file_path: str) -> str:
        """
        Download translated document from blob storage
        
        Args:
            translation_result: Translation result with blob information
            original_file_path: Path to original file (for naming reference)
            
        Returns:
            Path to downloaded translated document
        """
        try:
            # Create temporary file for translated document
            original_path = Path(original_file_path)
            translated_filename = f"{original_path.name}"

            # Create temporary directory if needed
            temp_dir = Path("data/temp_translations")
            temp_dir.mkdir(parents=True, exist_ok=True)

            translated_file_path = temp_dir / translated_filename

            # Download translated blob
            if hasattr(translation_result, 'target_blob_name'):
                blob_name = translation_result.target_blob_name

                # Use the appropriate download method
                if hasattr(self.blob_storage, 'get_blob_storage_manager'):
                    blob_manager = self.blob_storage.get_blob_storage_manager()
                    # Download to temp then copy to final location
                    try:
                        temp_path = blob_manager.download_to_temp(blob_name)
                        import shutil
                        shutil.move(temp_path, str(translated_file_path))
                    except Exception as download_error:
                        logger.warning(f"Failed to download using blob manager: {download_error}")
                        # Fallback: try direct download to our target path
                        success = blob_manager.download_blob_to_file(blob_name, str(translated_file_path))
                        if not success:
                            raise Exception(f"Failed to download translated document: {download_error}")
                elif hasattr(self.blob_storage, 'download_blob_to_temp'):
                    temp_path = self.blob_storage.download_blob_to_temp(blob_name)
                    import shutil
                    shutil.move(temp_path, str(translated_file_path))
                elif hasattr(self.blob_storage, 'download_blob_to_file'):
                    success = self.blob_storage.download_blob_to_file(blob_name, str(translated_file_path))
                    if not success:
                        raise Exception("Failed to download translated document from blob storage")
                else:
                    raise Exception("No suitable download method available in blob storage service")

                logger.info(f"Downloaded translated document: {translated_file_path}")
                return str(translated_file_path)
            else:
                raise Exception("No target blob information in translation result")

        except Exception as e:
            logger.error(f"Error downloading translated document: {e}")
            raise

    async def _cleanup_temp_blobs(self, blob_names: List[str]):
        """
        Cleanup temporary blobs used during translation
        
        Args:
            blob_names: List of blob names to delete
        """
        if not self.config.cleanup_after_processing:
            return

        for blob_name in blob_names:
            try:
                # Use appropriate delete method
                if hasattr(self.blob_storage, 'get_blob_storage_manager'):
                    blob_manager = self.blob_storage.get_blob_storage_manager()
                    blob_manager.delete_blob(blob_name)
                elif hasattr(self.blob_storage, 'delete_blob'):
                    self.blob_storage.delete_blob(blob_name)
                else:
                    logger.warning(f"No delete method available for blob {blob_name}")
                    continue

                logger.debug(f"Deleted temp blob: {blob_name}")
            except Exception as e:
                logger.warning(f"Failed to cleanup temp blob {blob_name}: {e}")

    async def cleanup_translation_artifacts(self, translation_result: Optional[DocumentTranslationResult]):
        """
        Cleanup artifacts from translation process
        
        Args:
            translation_result: Translation result with cleanup information
        """
        if not translation_result or not self.config.cleanup_after_processing:
            return

        # Cleanup temp blobs
        blob_names = []
        if hasattr(translation_result, 'source_blob_name'):
            blob_names.append(translation_result.source_blob_name)
        if hasattr(translation_result, 'target_blob_name'):
            blob_names.append(translation_result.target_blob_name)

        if blob_names:
            await self._cleanup_temp_blobs(blob_names)

    def get_translation_stats(self) -> Dict[str, Any]:
        """
        Get translation service statistics and configuration
        
        Returns:
            Dictionary with service statistics
        """
        return {
            "translation_enabled": self.config.enabled,
            "target_language": self.config.target_language,
            "translator_configured": bool(self.translator),
            "blob_storage_configured": bool(self.blob_storage),
            "supported_formats": self.config.supported_formats,
            "auto_detect_source": self.config.auto_detect_source,
            "translate_image_text": self.config.translate_image_text,
            "translation_timeout": self.config.translation_timeout
        }

    async def translate_document_async(self,
                                       file_path: str,
                                       target_language: Optional[str] = None,
                                       source_language: Optional[str] = None) -> DocumentTranslationResult:
        """
        Standalone method to translate a document asynchronously
        
        Args:
            file_path: Path to document to translate
            target_language: Target language (defaults to config)
            source_language: Source language (None for auto-detect)
            
        Returns:
            DocumentTranslationResult with translation status
        """
        if not self.translator:
            return DocumentTranslationResult(
                job_id="",
                status=TranslationStatus.FAILED,
                error_message="Document translator not configured"
            )

        target_lang = target_language or self.config.target_language

        return await self._translate_document_via_blob_storage(
            source_file_path=file_path,
            detected_language=source_language
        )

    def is_translation_enabled(self) -> bool:
        """Check if translation is enabled and configured"""
        return self.config.enabled and bool(self.translator)

    def get_supported_formats(self) -> List[str]:
        """Get list of supported formats for translation"""
        return self.config.supported_formats.copy()


# Factory function for dependency injection
def create_document_translation_service(blob_storage_service=None,
                                        config: DocumentTranslationConfig = None) -> DocumentTranslationService:
    """
    Factory function to create DocumentTranslationService with dependency injection
    
    Args:
        blob_storage_service: Azure Blob Storage service
        config: Translation configuration
        
    Returns:
        Configured DocumentTranslationService instance
    """
    return DocumentTranslationService(
        blob_storage_service=blob_storage_service,
        config=config
    )
