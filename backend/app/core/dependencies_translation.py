"""
Dependencies and service configuration for document translation integration
"""

import logging
from functools import lru_cache
from typing import Dict, Any

from fastapi import Depends

from app.application.services.document_translation_service import (
    DocumentTranslationService,
    DocumentTranslationConfig
)
from app.application.services.enhanced_document_processing_service import (
    EnhancedDocumentProcessingService,
)
from app.application.services.resilient_document_service import ResilientDocumentService
from app.core.config import settings
# Import base dependencies and services
from app.core.dependencies import (
    get_resilient_document_service,
)

logger = logging.getLogger(__name__)


@lru_cache()
def get_translation_config() -> DocumentTranslationConfig:
    """
    Create document translation configuration from settings
    
    Returns:
        DocumentTranslationConfig
    """
    return DocumentTranslationConfig(
        enabled=settings.DOCUMENT_TRANSLATION_ENABLED,
        target_language=settings.PRIMARY_LANGUAGE,
        auto_detect_source=True,
        source_language_override=None,
        translate_image_text=False,
        cleanup_after_processing=True,
        translation_timeout=settings.DOCUMENT_TRANSLATION_TIMEOUT
    )


def get_document_translation_service(
        resilient_service: ResilientDocumentService = Depends(get_resilient_document_service)
) -> DocumentTranslationService:
    """
    Get configured Document Translation Service
    
    Args:
        resilient_service: Base ResilientDocumentService with blob storage
        
    Returns:
        Configured DocumentTranslationService
    """
    # Extract blob storage service from resilient service
    blob_storage_service = getattr(resilient_service.base_service, "blob_storage", None)

    # Get configuration
    config = get_translation_config()

    # Create translation service
    translation_service = DocumentTranslationService(
        blob_storage_service=blob_storage_service,
        config=config
    )

    # Log service status
    if translation_service.is_translation_enabled():
        logger.info("Document Translation Service enabled and configured")
    else:
        logger.warning("Document Translation Service not enabled or properly configured")

    return translation_service


DocumentTranslationServiceDep = Depends(get_document_translation_service)


def get_enhanced_document_service(
        resilient_service: ResilientDocumentService = Depends(get_resilient_document_service),
        translation_service: DocumentTranslationService = DocumentTranslationServiceDep,
) -> EnhancedDocumentProcessingService:
    """
    Get Enhanced Document Service with translation integration
    
    Args:
        resilient_service: Base ResilientDocumentService
        translation_service: DocumentTranslationService
        
    Returns:
        EnhancedDocumentProcessingService with translation support and FastText language detection
    """
    # Get base processing service
    base_document_service = resilient_service.base_service

    language_detector = None

    # Create enhanced service
    return EnhancedDocumentProcessingService(
        base_document_service=base_document_service,
        translation_service=translation_service,
        language_detector=language_detector
    )


EnhancedDocumentServiceDep = Depends(get_enhanced_document_service)


# Example of enhanced processing function
async def process_document_with_translation(
        file_path: str,
        enhanced_service: EnhancedDocumentProcessingService = None
) -> Dict[str, Any]:
    """
    Example function showing how to process document with translation
    
    Args:
        file_path: Path to document file
        enhanced_service: Enhanced document service with translation support
        
    Returns:
        Processing statistics
    """
    if not enhanced_service:
        # Create service with default settings if not provided
        resilient_service = get_resilient_document_service()
        translation_service = get_document_translation_service(resilient_service)
        enhanced_service = get_enhanced_document_service(resilient_service, translation_service)

    # Process document with translation
    return await enhanced_service.process_document_with_translation(file_path)
