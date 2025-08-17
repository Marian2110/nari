#!/usr/bin/env python3
"""
Test script for new SOLID document processing architecture.
Validates that all components work together correctly.
"""

import sys
import os
import logging

# Add the backend directory to the path
sys.path.append(os.path.join(os.path.dirname(__file__), 'backend'))

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def test_service_creation():
    """Test that all SOLID document processing services can be created."""
    try:
        logger.info("🧪 Testing SOLID document processing service creation...")
        
        # Import factory
        from app.application.factories.unified_service_factory import UnifiedServiceFactory
        
        # Create factory
        factory = UnifiedServiceFactory()
        logger.info("✅ Factory created successfully")
        
        # Test document processor
        doc_processor = factory.create_document_processor()
        logger.info(f"✅ Document processor: {doc_processor.__class__.__name__}")
        logger.info(f"📄 Supported formats: {doc_processor.get_supported_formats()}")
        
        # Test embedding service
        embedding_service = factory.create_embedding_service()
        logger.info(f"✅ Embedding service: {embedding_service.__class__.__name__}")
        logger.info(f"🔢 Embedding dimensions: {embedding_service.get_embedding_dimensions()}")
        
        # Test vector store
        vector_store = factory.create_vector_store()
        logger.info(f"✅ Vector store: {vector_store.__class__.__name__}")
        
        # Test blob storage
        blob_storage = factory.create_blob_storage_service()
        logger.info(f"✅ Blob storage: {blob_storage.__class__.__name__}")
        logger.info(f"📦 Blob storage available: {blob_storage.is_available()}")
        
        # Test search service
        search_service = factory.create_document_search_service()
        logger.info(f"✅ Search service: {search_service.__class__.__name__}")
        
        # Test complete management service
        management_service = factory.create_document_management_service()
        logger.info(f"✅ Management service: {management_service.__class__.__name__}")
        
        # Get service info
        service_info = management_service.get_service_info()
        logger.info(f"🔧 Service configuration: {service_info}")
        
        # Get statistics
        stats = factory.get_service_stats()
        logger.info(f"📊 Factory statistics: {stats}")
        
        logger.info("✅ All SOLID services created successfully!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Service creation failed: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False


def test_dependency_injection():
    """Test that dependency injection works correctly."""
    try:
        logger.info("🧪 Testing dependency injection...")
        
        from app.application.factories.unified_service_factory import UnifiedServiceFactory
        from app.application.services.document_processing.document_management_service import DocumentManagementService
        
        factory = UnifiedServiceFactory()
        
        # Create individual services
        doc_processor = factory.create_document_processor()
        embedding_service = factory.create_embedding_service()
        vector_store = factory.create_vector_store()
        
        # Manually create management service with DI
        management_service = DocumentManagementService(
            document_processor=doc_processor,
            embedding_service=embedding_service,
            vector_store=vector_store
        )
        
        logger.info(f"✅ Manual DI works: {management_service.__class__.__name__}")
        
        # Compare with factory-created service
        factory_service = factory.create_document_management_service()
        
        # Both should work
        manual_info = management_service.get_service_info()
        factory_info = factory_service.get_service_info()
        
        logger.info(f"🔧 Manual service info: {manual_info}")
        logger.info(f"🏭 Factory service info: {factory_info}")
        
        logger.info("✅ Dependency injection working correctly!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Dependency injection test failed: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False


def test_interface_compliance():
    """Test that all services implement their interfaces correctly."""
    try:
        logger.info("🧪 Testing interface compliance...")
        
        from app.application.factories.unified_service_factory import UnifiedServiceFactory
        from app.application.interfaces.document_processing import (
            IDocumentProcessor, IEmbeddingService, IBlobStorageService,
            IDocumentSearchService, IVectorStoreService, IDocumentManagementService
        )
        
        factory = UnifiedServiceFactory()
        
        # Test each service implements its interface
        services_to_test = [
            (factory.create_document_processor(), IDocumentProcessor, "Document Processor"),
            (factory.create_embedding_service(), IEmbeddingService, "Embedding Service"), 
            (factory.create_blob_storage_service(), IBlobStorageService, "Blob Storage Service"),
            (factory.create_vector_store(), IVectorStoreService, "Vector Store Service"),
            (factory.create_document_search_service(), IDocumentSearchService, "Document Search Service"),
            (factory.create_document_management_service(), IDocumentManagementService, "Document Management Service")
        ]
        
        for service, interface, name in services_to_test:
            if isinstance(service, interface):
                logger.info(f"✅ {name} implements {interface.__name__}")
            else:
                raise ValueError(f"{name} does not implement {interface.__name__}")
        
        logger.info("✅ All services comply with their interfaces!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Interface compliance test failed: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False


def test_app_startup():
    """Test that the app can start with new services."""
    try:
        logger.info("🧪 Testing application startup compatibility...")
        
        # Try to import main app components
        from app.main import app
        from app.dependencies import get_document_service
        from app.application.factories.unified_service_factory import get_global_service_factory
        
        logger.info("✅ App imports successful")
        
        # Test that factory integration doesn't break existing deps
        doc_service = get_document_service()
        logger.info(f"✅ Existing document service works: {doc_service.__class__.__name__}")
        
        # Test global factory
        global_factory = get_global_service_factory()
        logger.info(f"✅ Global factory accessible: {global_factory.__class__.__name__}")
        
        logger.info("✅ Application startup compatibility confirmed!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Application startup test failed: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False


def main():
    """Run all tests."""
    logger.info("🚀 Starting SOLID Document Processing Architecture Tests")
    
    tests = [
        ("Service Creation", test_service_creation),
        ("Dependency Injection", test_dependency_injection), 
        ("Interface Compliance", test_interface_compliance),
        ("App Startup Compatibility", test_app_startup)
    ]
    
    results = {}
    
    for test_name, test_func in tests:
        logger.info(f"\n{'='*50}")
        logger.info(f"Running: {test_name}")
        logger.info(f"{'='*50}")
        
        results[test_name] = test_func()
        
        if results[test_name]:
            logger.info(f"✅ {test_name}: PASSED")
        else:
            logger.error(f"❌ {test_name}: FAILED")
    
    # Summary
    logger.info(f"\n{'='*50}")
    logger.info("🎯 TEST SUMMARY")
    logger.info(f"{'='*50}")
    
    passed = sum(1 for result in results.values() if result)
    total = len(results)
    
    for test_name, result in results.items():
        status = "✅ PASSED" if result else "❌ FAILED"
        logger.info(f"{test_name}: {status}")
    
    logger.info(f"\n📊 Overall: {passed}/{total} tests passed")
    
    if passed == total:
        logger.info("🎉 All tests passed! SOLID architecture is working correctly.")
        return True
    else:
        logger.error(f"⚠️ {total - passed} test(s) failed. Check logs above.")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
