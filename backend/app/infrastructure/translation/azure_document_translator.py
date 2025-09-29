"""
Azure Document Translation Service - Official API Implementation
Based on Microsoft's Document Translation REST API documentation
https://docs.microsoft.com/en-us/azure/cognitive-services/translator/document-translation/
"""

import asyncio
import logging
import time
from dataclasses import dataclass
from enum import Enum
from typing import Dict, Any, Optional, List

import aiohttp

logger = logging.getLogger(__name__)


class TranslationStatus(Enum):
    """Document translation status as per Azure API"""
    NOT_STARTED = "NotStarted"
    RUNNING = "Running"
    SUCCEEDED = "Succeeded"
    FAILED = "Failed"
    CANCELLED = "Cancelled"
    CANCELLING = "Cancelling"


class StorageType(Enum):
    """Storage type for translation source"""
    FOLDER = "Folder"  # Default - translate all files in container
    FILE = "File"  # Translate specific file


@dataclass
class DocumentTranslationResult:
    """Result of a document translation operation"""
    job_id: str
    status: TranslationStatus
    source_language: Optional[str] = None
    target_language: str = "ro"
    documents_total: int = 0
    documents_succeeded: int = 0
    documents_failed: int = 0
    documents_in_progress: int = 0
    total_characters_charged: int = 0
    translated_document_urls: List[str] = None
    error_message: Optional[str] = None
    processing_time: Optional[float] = None
    created_datetime: Optional[str] = None
    last_action_datetime: Optional[str] = None


class AzureDocumentTranslator:
    """
    Azure Document Translation API client following Microsoft's official implementation
    Translates entire documents while preserving structure and formatting
    """

    def __init__(self,
                 translator_key: str,
                 translator_endpoint: str,
                 translator_region: str,
                 target_language: str = "ro",
                 api_version: str = "v1.1"):
        """
        Initialize Document Translator with Azure credentials
        
        Args:
            translator_key: Azure Translator subscription key
            translator_endpoint: Custom domain endpoint (e.g., https://YOUR-RESOURCE.cognitiveservices.azure.com)
            translator_region: Azure region (e.g., westeurope)
            target_language: Default target language (default: Romanian)
            api_version: API version (default: v1.1)
        """
        self.translator_key = translator_key
        self.translator_endpoint = translator_endpoint.rstrip('/')
        self.translator_region = translator_region
        self.target_language = target_language
        self.api_version = api_version

        # Build the base API URL as per Microsoft documentation
        self.base_url = f"{self.translator_endpoint}/translator/text/batch/{api_version}"

        # Standard headers for all requests
        self.headers = {
            'Ocp-Apim-Subscription-Key': self.translator_key,
            'Content-Type': 'application/json'
        }

        # Request timeout settings
        self.request_timeout = 30
        self.polling_timeout = 1800  # 30 minutes max
        self.polling_interval = 10  # Start with 10 seconds

        logger.info(f"Azure Document Translator initialized for target language: {target_language}")
        logger.debug(f"Base URL: {self.base_url}")

    async def translate_document_container(self,
                                           source_container_sas_url: str,
                                           target_container_sas_url: str,
                                           source_language: Optional[str] = None,
                                           target_language: Optional[str] = None,
                                           prefix: Optional[str] = None,
                                           suffix: Optional[str] = None) -> DocumentTranslationResult:
        """
        Translate all documents in a container (Folder mode)
        
        Args:
            source_container_sas_url: Source container URL with SAS token (read, list permissions)
            target_container_sas_url: Target container URL with SAS token (write, list permissions)
            source_language: Source language code (None for auto-detect)
            target_language: Target language code (defaults to instance default)
            prefix: Optional prefix to filter source documents
            suffix: Optional suffix to filter source documents (e.g., ".pdf")
            
        Returns:
            DocumentTranslationResult with operation details
        """
        target_lang = target_language or self.target_language

        # Build request payload as per Microsoft documentation
        payload = {
            "inputs": [
                {
                    "storageType": StorageType.FOLDER.value,
                    "source": {
                        "sourceUrl": source_container_sas_url,
                        "storageSource": "AzureBlob"
                    },
                    "targets": [
                        {
                            "targetUrl": target_container_sas_url,
                            "storageSource": "AzureBlob",
                            "category": "general",
                            "language": target_lang
                        }
                    ]
                }
            ]
        }

        # Add optional source language
        if source_language:
            payload["inputs"][0]["source"]["language"] = source_language

        # Add optional filters
        if prefix:
            payload["inputs"][0]["source"]["prefix"] = prefix
        if suffix:
            payload["inputs"][0]["source"]["suffix"] = suffix

        return await self._submit_and_poll_translation(payload, target_lang)

    async def translate_single_document(self,
                                        source_document_sas_url: str,
                                        target_document_sas_url: str,
                                        source_language: Optional[str] = None,
                                        target_language: Optional[str] = None,
                                        glossary_url: Optional[str] = None) -> DocumentTranslationResult:
        """
        Translate a specific document (File mode)
        
        Args:
            source_document_sas_url: Source document URL with SAS token (read permissions)
            target_document_sas_url: Target document URL with SAS token (write permissions)
            source_language: Source language code (None for auto-detect)
            target_language: Target language code (defaults to instance default)
            glossary_url: Optional glossary URL for custom translations
            
        Returns:
            DocumentTranslationResult with operation details
        """
        target_lang = target_language or self.target_language

        # Build request payload for single file translation
        target_config = {
            "targetUrl": target_document_sas_url,
            "storageSource": "AzureBlob",
            "category": "general",
            "language": target_lang
        }

        # Add glossary if provided
        if glossary_url:
            target_config["glossaries"] = [
                {
                    "glossaryUrl": glossary_url,
                    "format": "xliff"  # Assuming XLIFF format
                }
            ]

        payload = {
            "inputs": [
                {
                    "storageType": StorageType.FILE.value,
                    "source": {
                        "sourceUrl": source_document_sas_url,
                        "storageSource": "AzureBlob"
                    },
                    "targets": [target_config]
                }
            ]
        }

        # Add optional source language
        if source_language:
            payload["inputs"][0]["source"]["language"] = source_language

        return await self._submit_and_poll_translation(payload, target_lang)

    async def translate_document_with_image_text(self,
                                                 source_document_sas_url: str,
                                                 target_document_sas_url: str,
                                                 source_language: Optional[str] = None,
                                                 target_language: Optional[str] = None) -> DocumentTranslationResult:
        """
        Translate document including text within images (.docx only)
        Requires Azure AI Foundry resource (not standalone Translator)
        
        Args:
            source_document_sas_url: Source .docx document URL with SAS token
            target_document_sas_url: Target document URL with SAS token
            source_language: Source language code (None for auto-detect)
            target_language: Target language code (defaults to instance default)
            
        Returns:
            DocumentTranslationResult with image processing statistics
        """
        target_lang = target_language or self.target_language

        payload = {
            "inputs": [
                {
                    "storageType": StorageType.FILE.value,
                    "source": {
                        "sourceUrl": source_document_sas_url,
                        "storageSource": "AzureBlob"
                    },
                    "targets": [
                        {
                            "targetUrl": target_document_sas_url,
                            "storageSource": "AzureBlob",
                            "category": "general",
                            "language": target_lang
                        }
                    ]
                }
            ],
            "options": {
                "experimental": False,
                "translateTextWithinImage": True  # Enable image text translation
            }
        }

        # Add optional source language
        if source_language:
            payload["inputs"][0]["source"]["language"] = source_language

        return await self._submit_and_poll_translation(payload, target_lang)

    async def _submit_and_poll_translation(self, payload: Dict[str, Any],
                                           target_language: str) -> DocumentTranslationResult:
        """
        Submit translation job and poll for completion
        
        Args:
            payload: Translation request payload
            target_language: Target language code
            
        Returns:
            DocumentTranslationResult with final status
        """
        start_time = time.time()

        try:
            # Step 1: Submit translation job
            job_id = await self._submit_translation_job(payload)
            if not job_id:
                return DocumentTranslationResult(
                    job_id="",
                    status=TranslationStatus.FAILED,
                    target_language=target_language,
                    error_message="Failed to submit translation job"
                )

            logger.info(f"Translation job submitted: {job_id}")

            # Step 2: Poll for completion
            result = await self._poll_translation_status(job_id)
            result.processing_time = time.time() - start_time
            result.target_language = target_language

            return result

        except Exception as e:
            logger.error(f"Translation operation failed: {e}")
            return DocumentTranslationResult(
                job_id="",
                status=TranslationStatus.FAILED,
                target_language=target_language,
                error_message=str(e),
                processing_time=time.time() - start_time
            )

    async def _submit_translation_job(self, payload: Dict[str, Any]) -> Optional[str]:
        """
        Submit translation job to Azure API
        
        Args:
            payload: Translation request payload
            
        Returns:
            Job ID if successful, None if failed
        """
        url = f"{self.base_url}/batches"

        try:
            timeout = aiohttp.ClientTimeout(total=self.request_timeout)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(url, headers=self.headers, json=payload) as response:

                    logger.debug(f"POST {url} - Status: {response.status}")

                    if response.status == 202:  # Accepted
                        # Extract job ID from Operation-Location header
                        operation_location = response.headers.get('Operation-Location', '')
                        if operation_location:
                            # Format: .../translator/text/batch/v1.1/batches/{job_id}
                            job_id = operation_location.split('/')[-1].split('?')[0]
                            return job_id
                        else:
                            logger.error("No Operation-Location header in response")
                            return None
                    else:
                        error_text = await response.text()
                        logger.error(f"Translation job submission failed: {response.status} - {error_text}")
                        return None

        except Exception as e:
            logger.error(f"Error submitting translation job: {e}")
            return None

    async def _poll_translation_status(self, job_id: str) -> DocumentTranslationResult:
        """
        Poll translation job status until completion
        
        Args:
            job_id: Translation job ID
            
        Returns:
            DocumentTranslationResult with final status
        """
        url = f"{self.base_url}/batches/{job_id}"
        start_time = time.time()
        current_interval = self.polling_interval

        try:
            timeout = aiohttp.ClientTimeout(total=self.request_timeout)
            async with aiohttp.ClientSession(timeout=timeout) as session:

                while (time.time() - start_time) < self.polling_timeout:
                    async with session.get(url, headers=self.headers) as response:

                        if response.status == 200:
                            data = await response.json()
                            result = self._parse_translation_status(job_id, data)

                            logger.debug(f"Job {job_id} status: {result.status.value}")

                            # Check if job is completed (success or failure)
                            if result.status in [TranslationStatus.SUCCEEDED,
                                                 TranslationStatus.FAILED,
                                                 TranslationStatus.CANCELLED]:
                                return result

                            # Job still running, wait before next poll
                            logger.debug(f"Job {job_id} still {result.status.value}, waiting {current_interval}s")
                            await asyncio.sleep(current_interval)

                            # Exponential backoff with max limit
                            current_interval = min(current_interval * 1.2, 60)

                        else:
                            error_text = await response.text()
                            logger.error(f"Error polling job status: {response.status} - {error_text}")
                            return DocumentTranslationResult(
                                job_id=job_id,
                                status=TranslationStatus.FAILED,
                                error_message=f"Polling error: HTTP {response.status}"
                            )

                # Timeout reached
                logger.error(f"Translation job {job_id} polling timeout")
                return DocumentTranslationResult(
                    job_id=job_id,
                    status=TranslationStatus.FAILED,
                    error_message=f"Polling timeout after {self.polling_timeout} seconds"
                )

        except Exception as e:
            logger.error(f"Error during polling: {e}")
            return DocumentTranslationResult(
                job_id=job_id,
                status=TranslationStatus.FAILED,
                error_message=str(e)
            )

    def _parse_translation_status(self, job_id: str, data: Dict[str, Any]) -> DocumentTranslationResult:
        """
        Parse translation status response from Azure API
        
        Args:
            job_id: Translation job ID
            data: Response data from Azure API
            
        Returns:
            DocumentTranslationResult with parsed information
        """
        try:
            # Parse main status
            status_str = data.get('status', 'Unknown')
            try:
                status = TranslationStatus(status_str)
            except ValueError:
                status = TranslationStatus.FAILED

            # Parse summary statistics
            summary = data.get('summary', {})

            result = DocumentTranslationResult(
                job_id=job_id,
                status=status,
                documents_total=summary.get('total', 0),
                documents_succeeded=summary.get('success', 0),
                documents_failed=summary.get('failed', 0),
                documents_in_progress=summary.get('inProgress', 0),
                total_characters_charged=summary.get('totalCharacterCharged', 0),
                created_datetime=data.get('createdDateTimeUtc'),
                last_action_datetime=data.get('lastActionDateTimeUtc')
            )

            # Parse image processing statistics if available (new feature)
            if 'totalImageScansSucceeded' in summary:
                logger.info(f"Image scans succeeded: {summary.get('totalImageScansSucceeded', 0)}")
                logger.info(f"Image scans failed: {summary.get('totalImageScansFailed', 0)}")

            # Parse error information if job failed
            if status == TranslationStatus.FAILED:
                error_info = data.get('error', {})
                if error_info:
                    result.error_message = error_info.get('message', 'Translation job failed')

            return result

        except Exception as e:
            logger.error(f"Error parsing translation status: {e}")
            return DocumentTranslationResult(
                job_id=job_id,
                status=TranslationStatus.FAILED,
                error_message=f"Failed to parse status response: {str(e)}"
            )

    async def get_translation_status(self, job_id: str) -> DocumentTranslationResult:
        """
        Get current status of a translation job
        
        Args:
            job_id: Translation job ID
            
        Returns:
            DocumentTranslationResult with current status
        """
        url = f"{self.base_url}/batches/{job_id}"

        try:
            timeout = aiohttp.ClientTimeout(total=self.request_timeout)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(url, headers=self.headers) as response:

                    if response.status == 200:
                        data = await response.json()
                        return self._parse_translation_status(job_id, data)
                    else:
                        error_text = await response.text()
                        logger.error(f"Error getting translation status: {response.status} - {error_text}")
                        return DocumentTranslationResult(
                            job_id=job_id,
                            status=TranslationStatus.FAILED,
                            error_message=f"HTTP {response.status}: {error_text}"
                        )

        except Exception as e:
            logger.error(f"Error getting translation status: {e}")
            return DocumentTranslationResult(
                job_id=job_id,
                status=TranslationStatus.FAILED,
                error_message=str(e)
            )

    async def cancel_translation(self, job_id: str) -> bool:
        """
        Cancel a running or queued translation job
        
        Args:
            job_id: Translation job ID
            
        Returns:
            True if cancellation request was accepted
        """
        url = f"{self.base_url}/batches/{job_id}"

        try:
            timeout = aiohttp.ClientTimeout(total=self.request_timeout)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.delete(url, headers=self.headers) as response:

                    if response.status in [200, 202]:
                        logger.info(f"Translation job {job_id} cancellation requested")
                        return True
                    else:
                        error_text = await response.text()
                        logger.error(f"Failed to cancel job: {response.status} - {error_text}")
                        return False

        except Exception as e:
            logger.error(f"Error canceling translation job: {e}")
            return False

    async def get_supported_formats(self) -> List[Dict[str, Any]]:
        """
        Get list of supported document formats
        
        Returns:
            List of supported format information
        """
        url = f"{self.base_url}/formats?type=document"

        try:
            timeout = aiohttp.ClientTimeout(total=self.request_timeout)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(url, headers=self.headers) as response:

                    if response.status == 200:
                        data = await response.json()
                        return data.get('value', [])
                    else:
                        logger.error(f"Error getting supported formats: {response.status}")
                        return []

        except Exception as e:
            logger.error(f"Error getting supported formats: {e}")
            return []

    def get_supported_extensions(self) -> List[str]:
        """
        Get list of supported file extensions
        Based on Microsoft documentation
        """
        return [
            '.pdf', '.docx', '.doc', '.xlsx', '.xls', '.pptx', '.ppt',
            '.html', '.htm', '.txt', '.rtf', '.odt', '.ods', '.odp',
            '.tsv', '.csv', '.xlf', '.xliff'
        ]

    def is_configured(self) -> bool:
        """Check if translator is properly configured"""
        return all([
            self.translator_key,
            self.translator_endpoint,
            self.translator_region
        ])

    async def get_all_translation_jobs(self) -> List[Dict[str, Any]]:
        """
        Get list of all translation jobs (for monitoring/admin purposes)
        
        Returns:
            List of translation job summaries
        """
        url = f"{self.base_url}/batches"

        try:
            timeout = aiohttp.ClientTimeout(total=self.request_timeout)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(url, headers=self.headers) as response:

                    if response.status == 200:
                        data = await response.json()
                        return data.get('value', [])
                    else:
                        logger.error(f"Error getting translation jobs: {response.status}")
                        return []

        except Exception as e:
            logger.error(f"Error getting translation jobs: {e}")
            return []
