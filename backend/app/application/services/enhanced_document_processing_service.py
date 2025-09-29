"""
Enhanced Document Processing Service with Translation Integration
Shows how to integrate Azure Document Translation into the existing workflow
"""

import logging
import time
from pathlib import Path
from typing import Dict, Any, Optional, List

from app.application.services.document_processing_service import DocumentProcessingService
from app.application.services.document_translation_service import (
    DocumentTranslationService,
    DocumentTranslationConfig
)
from app.infrastructure.translation.azure_document_translator import TranslationStatus

logger = logging.getLogger(__name__)


class EnhancedDocumentProcessingService:
    """
    Enhanced Document Processing Service that integrates translation
    
    Workflow:
    1. Document Upload
    2. Language Detection (optional)
    3. Document Translation (if needed)
    4. Docling Processing (on translated document)
    5. Embedding Generation
    6. Vector Storage
    7. Cleanup
    """

    def __init__(self,
                 base_document_service: DocumentProcessingService,
                 translation_service: DocumentTranslationService,
                 language_detector=None):
        """
        Initialize Enhanced Document Processing Service
        
        Args:
            base_document_service: Base DocumentProcessingService
            translation_service: DocumentTranslationService for pre-processing translation
            language_detector: Optional language detection service
        """
        self.base_service = base_document_service
        self.translation_service = translation_service
        self.language_detector = language_detector

        logger.info("Enhanced Document Processing Service initialized with translation support")

    async def process_document_with_translation(self, file_path: str) -> Dict[str, Any]:
        """
        Process document with optional translation before Docling processing
        
        Args:
            file_path: Path to the document file
            
        Returns:
            Processing statistics including translation information
        """
        start_time = time.time()
        file_name = Path(file_path).name

        logger.info(f"Starting enhanced document processing: {file_name}")

        try:
            # Step 1: Language Detection (optional)
            detected_language = None
            if self.language_detector:
                detected_language = await self._detect_document_language(file_path)
                logger.info(f"Detected language for {file_name}: {detected_language}")

            # Step 2: Translation (if needed)
            processing_file_path = file_path
            translation_result = None

            if self.translation_service.is_translation_enabled():
                processing_file_path, translation_result = await self.translation_service.translate_document_for_processing(
                    original_file_path=file_path,
                    detected_language=detected_language
                )
            else:
                logger.debug("Translation service disabled, proceeding with original document")

            # Step 3: Document Processing with Docling (on potentially translated document)
            try:
                # Determine if document was translated
                is_translated = bool(translation_result)

                # Process document chunks first
                chunks = self.base_service.process_document(processing_file_path)

                # Add is_translated flag to all chunk metadata
                if is_translated:
                    for chunk in chunks:
                        chunk['metadata']['is_translated'] = True
                        logger.debug(f"Added is_translated=True flag to chunk from {file_name}")

                # Generate embeddings and store in vector store
                texts = [chunk['page_content'] for chunk in chunks]
                logger.info(f"Generating embeddings for {len(texts)} chunks")
                embeddings = self.base_service._embeddings.embed_documents(texts)

                # Add to vector store with enhanced metadata
                self.base_service.vector_store.add_documents(chunks, embeddings)

                # Calculate processing statistics
                processing_time = time.time() - start_time
                processing_stats = {
                    "file_name": file_name,
                    "chunks_created": len(chunks),
                    "processing_time_seconds": round(processing_time, 2),
                    "average_chunk_length": round(sum(len(c["page_content"]) for c in chunks) / len(chunks)),
                    "content_types": list({c["metadata"]["content_type"] for c in chunks}),
                    "total_pages": len({page for c in chunks for page in c["metadata"].get("pages", []) if page}),
                    "has_tables": any(c["metadata"]["has_tables"] for c in chunks),
                    "has_formulas": any(c["metadata"]["has_formulas"] for c in chunks),
                    "is_translated": is_translated  # Add flag to stats as well
                }

                logger.info(
                    f"Successfully processed {file_name}: {processing_stats['chunks_created']} chunks (translated: {is_translated})")

            except Exception as e:
                logger.error(f"Document processing failed: {e}")
                # Cleanup translation artifacts on processing failure
                if translation_result:
                    await self.translation_service.cleanup_translation_artifacts(translation_result)
                raise

            # Step 4: Cleanup translation artifacts (but keep translated file for now)
            if translation_result:
                await self.translation_service.cleanup_translation_artifacts(translation_result)

                # DON'T remove temporary translated file yet - we'll need it for blob upload
                logger.debug(f"Keeping temporary translated file for blob upload: {processing_file_path}")

            # Step 5: Combine statistics
            total_time = time.time() - start_time
            enhanced_stats = self._build_enhanced_stats(
                processing_stats=processing_stats,
                translation_result=translation_result,
                detected_language=detected_language,
                total_processing_time=total_time,
                original_file_name=file_name,
                original_file_path=file_path,
                translated_file_path=processing_file_path if processing_file_path != file_path else None
            )

            logger.info(f"Enhanced document processing completed for {file_name} in {total_time:.1f}s")
            return enhanced_stats

        except Exception as e:
            logger.error(f"Enhanced document processing failed for {file_name}: {e}")
            raise

    async def _detect_document_language(self, file_path: str) -> Optional[str]:
        """
        Detect document language using configured language detector
        
        Args:
            file_path: Path to document
            
        Returns:
            Detected language code or None
        """
        try:
            if hasattr(self.language_detector, 'detect_document_language'):
                return await self.language_detector.detect_document_language(file_path)
            elif hasattr(self.language_detector, 'detect_language'):
                # Fallback to text-based detection using document title/metadata
                file_name = Path(file_path).stem
                return self.language_detector.detect_language(file_name)
            else:
                logger.warning("Language detector does not support document language detection")
                return None
        except Exception as e:
            logger.warning(f"Language detection failed: {e}")
            return None

    def _build_enhanced_stats(self,
                              processing_stats: Dict[str, Any],
                              translation_result: Optional[Any],
                              detected_language: Optional[str],
                              total_processing_time: float,
                              original_file_name: str,
                              original_file_path: Optional[str] = None,
                              translated_file_path: Optional[str] = None) -> Dict[str, Any]:
        """
        Build comprehensive statistics including translation information
        
        Args:
            processing_stats: Statistics from base document processing
            translation_result: Result from document translation (if performed)
            detected_language: Detected source language
            total_processing_time: Total processing time including translation
            original_file_name: Original file name
            
        Returns:
            Enhanced statistics dictionary
        """
        # Start with base processing stats
        stats = processing_stats.copy() if processing_stats else {}

        # Override file name to use original (not translated temp file name)
        stats["file_name"] = original_file_name
        stats["total_processing_time_seconds"] = round(total_processing_time, 2)

        # Add file path information for blob upload
        stats["file_paths"] = {
            "original_file_path": original_file_path,
            "translated_file_path": translated_file_path,
            "has_translated_version": bool(translated_file_path)
        }

        # Add language detection information
        stats["language_detection"] = {
            "detected_language": detected_language,
            "language_detector_available": bool(self.language_detector)
        }

        # Add translation information
        translation_info = {
            "translation_enabled": self.translation_service.is_translation_enabled(),
            "translation_performed": bool(translation_result),
            "translation_status": None,
            "translation_time_seconds": 0,
            "source_language": detected_language,
            "target_language": self.translation_service.config.target_language if self.translation_service.config else None,
            "characters_translated": 0,
            "translation_job_id": None
        }

        if translation_result:
            translation_info.update({
                "translation_status": translation_result.status.value if translation_result.status else "Unknown",
                "translation_time_seconds": round(translation_result.processing_time or 0, 2),
                "source_language": translation_result.source_language or detected_language,
                "target_language": translation_result.target_language,
                "characters_translated": translation_result.total_characters_charged,
                "translation_job_id": translation_result.job_id,
                "translation_success": translation_result.status == TranslationStatus.SUCCEEDED if translation_result.status else False
            })

            # Add translation error if failed
            if translation_result.status == TranslationStatus.FAILED:
                translation_info["translation_error"] = translation_result.error_message

        stats["translation"] = translation_info

        # Add workflow information
        stats["processing_workflow"] = {
            "steps_completed": ["upload", "language_detection", "translation", "docling_processing", "embedding",
                                "vector_storage"],
            "enhanced_processing": True,
            "base_processing_time": stats.get("processing_time_seconds", 0),
            "translation_time": translation_info["translation_time_seconds"],
            "docling_processing_time": stats.get("processing_time_seconds", 0) - translation_info[
                "translation_time_seconds"]
        }

        return stats

    # Delegate other methods to base service
    def search_documents(self, *args, **kwargs):
        """Delegate search to base service"""
        return self.base_service.search_documents(*args, **kwargs)

    def list_documents(self, *args, **kwargs):
        """Delegate list to base service"""
        return self.base_service.list_documents(*args, **kwargs)

    def delete_document(self, *args, **kwargs):
        """Delegate delete to base service"""
        return self.base_service.delete_document(*args, **kwargs)

    def get_supported_formats(self) -> List[str]:
        """Get supported formats (intersection of base service and translation service)"""
        base_formats = set(self.base_service.get_supported_formats())

        if self.translation_service.is_translation_enabled():
            translation_formats = set(self.translation_service.get_supported_formats())
            return list(base_formats.intersection(translation_formats))
        else:
            return list(base_formats)

    def get_comprehensive_statistics(self) -> Dict[str, Any]:
        """Get comprehensive statistics including translation service stats"""
        base_stats = self.base_service.get_statistics()
        translation_stats = self.translation_service.get_translation_stats()

        return {
            "document_processing": base_stats,
            "translation_service": translation_stats,
            "enhanced_features": {
                "translation_enabled": self.translation_service.is_translation_enabled(),
                "language_detection_enabled": bool(self.language_detector),
                "supported_formats": self.get_supported_formats(),
                "workflow": "upload → detect_language → translate → process → embed → store"
            }
        }

    async def translate_existing_document(self,
                                          document_name: str,
                                          target_language: Optional[str] = None) -> Dict[str, Any]:
        """
        Translate an existing document (for admin/maintenance purposes)
        
        Args:
            document_name: Name of existing document to translate
            target_language: Target language (defaults to service config)
            
        Returns:
            Translation result statistics
        """
        if not self.translation_service.is_translation_enabled():
            return {
                "success": False,
                "error": "Translation service not enabled",
                "document_name": document_name
            }

        try:
            # This would require integration with blob storage to get the original file
            # For now, return a placeholder implementation
            logger.info(f"Translation request for existing document: {document_name}")

            return {
                "success": False,
                "error": "Translation of existing documents not yet implemented",
                "document_name": document_name,
                "target_language": target_language or self.translation_service.config.target_language
            }

        except Exception as e:
            logger.error(f"Error translating existing document: {e}")
            return {
                "success": False,
                "error": str(e),
                "document_name": document_name
            }


# Factory function for creating enhanced service
def create_enhanced_document_processing_service(
        base_document_service: DocumentProcessingService,
        blob_storage_service=None,
        language_detector=None,
        translation_config: DocumentTranslationConfig = None
) -> EnhancedDocumentProcessingService:
    """
    Factory function to create EnhancedDocumentProcessingService
    
    Args:
        base_document_service: Base DocumentProcessingService
        blob_storage_service: Azure Blob Storage service for translation
        language_detector: Optional language detection service
        translation_config: Translation configuration
        
    Returns:
        Configured EnhancedDocumentProcessingService
    """
    # Create translation service
    translation_service = DocumentTranslationService(
        blob_storage_service=blob_storage_service,
        config=translation_config
    )

    return EnhancedDocumentProcessingService(
        base_document_service=base_document_service,
        translation_service=translation_service,
        language_detector=language_detector
    )
