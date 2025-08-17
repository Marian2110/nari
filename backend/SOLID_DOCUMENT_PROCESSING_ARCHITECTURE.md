# SOLID Document Processing Architecture

## Overview

This document describes the refactored document processing system that follows **SOLID principles** and **Clean Architecture**. The monolithic `DocumentProcessingService` has been broken down into focused, single-responsibility components with proper dependency injection.

## 🎯 SOLID Principles Applied

### 1. **Single Responsibility Principle (SRP)**
Each service has **one reason to change**:

- `DoclingDocumentProcessor` → Document conversion + chunking only
- `AzureOpenAIEmbeddingService` → Embedding generation only  
- `AzureBlobStorageService` → Blob storage operations only
- `VectorDocumentSearchService` → Vector similarity search only
- `PostgresVectorStoreAdapter` → Vector storage operations only
- `DocumentManagementService` → Service orchestration only

### 2. **Open/Closed Principle (OCP)**
System is **open for extension, closed for modification**:
- New implementations can be added via interfaces
- Existing code doesn't need modification for new features
- Example: Add new embedding service by implementing `IEmbeddingService`

### 3. **Liskov Substitution Principle (LSP)**
All implementations are **interchangeable via interfaces**:
- Any `IDocumentProcessor` can replace `DoclingDocumentProcessor`
- Any `IEmbeddingService` can replace `AzureOpenAIEmbeddingService`
- Client code works with interfaces, not concrete implementations

### 4. **Interface Segregation Principle (ISP)**
**Specific interfaces** for each concern:
- Clients only depend on interfaces they actually use
- No fat interfaces with unused methods
- Clear contracts for each responsibility

### 5. **Dependency Inversion Principle (DIP)**
**Depend on abstractions, not concretions**:
- High-level modules don't depend on low-level modules
- Both depend on abstractions (interfaces)
- Dependencies are injected, not hard-coded

## 🏗️ Architecture Components

### Interfaces (`app/application/interfaces/document_processing.py`)

```python
IDocumentProcessor      # Document conversion & chunking
IEmbeddingService       # Embedding generation  
IBlobStorageService     # Blob storage operations
IDocumentSearchService  # Document search operations
IVectorStoreService     # Vector storage operations
IDocumentManagementService    # Document management
IDocumentStatisticsService    # Statistics and reporting
```

### Implementations (`app/application/services/document_processing/`)

| Interface | Implementation | Responsibility |
|-----------|----------------|----------------|
| `IDocumentProcessor` | `DoclingDocumentProcessor` | Docling-based document conversion + chunking |
| `IEmbeddingService` | `AzureOpenAIEmbeddingService` | Azure OpenAI embedding generation with batching |
| `IBlobStorageService` | `AzureBlobStorageService` | Azure Blob Storage operations |
| `IDocumentSearchService` | `VectorDocumentSearchService` | Vector similarity search |
| `IVectorStoreService` | `PostgresVectorStoreAdapter` | PostgreSQL vector storage adapter |
| `IDocumentManagementService` | `DocumentManagementService` | Service orchestration |

## 🏭 Dependency Injection & Factory

### UnifiedServiceFactory

The `UnifiedServiceFactory` creates and manages all services with proper dependency injection:

```python
from app.application.factories.unified_service_factory import UnifiedServiceFactory

# Create factory
factory = UnifiedServiceFactory()

# Get services with all dependencies injected
document_processor = factory.create_document_processor()
embedding_service = factory.create_embedding_service()
management_service = factory.create_document_management_service()
```

### Service Creation Methods

```python
# Individual services
factory.create_document_processor()      # DoclingDocumentProcessor
factory.create_embedding_service()       # AzureOpenAIEmbeddingService  
factory.create_vector_store()           # PostgresVectorStoreAdapter
factory.create_blob_storage_service()   # AzureBlobStorageService
factory.create_document_search_service() # VectorDocumentSearchService

# Complete orchestration service
factory.create_document_management_service() # DocumentManagementService
```

## 📊 Usage Examples

### Basic Document Processing

```python
from app.application.factories.unified_service_factory import UnifiedServiceFactory

factory = UnifiedServiceFactory()
management_service = factory.create_document_management_service()

# Process and store document
stats = management_service.process_and_store_document("/path/to/document.pdf")
print(f"Processed {stats['chunks_created']} chunks in {stats['processing_time_seconds']}s")

# Search documents
results = management_service.search_documents("machine learning", k=5)
for result in results:
    print(f"Score: {result['score']:.3f} - {result['content'][:100]}...")
```

### Custom Service Composition

```python
from app.application.services.document_processing import (
    DoclingDocumentProcessor, 
    AzureOpenAIEmbeddingService,
    DocumentManagementService
)

# Manual dependency injection
doc_processor = DoclingDocumentProcessor()
embedding_service = AzureOpenAIEmbeddingService()
vector_store = factory.create_vector_store()

# Custom composition
management_service = DocumentManagementService(
    document_processor=doc_processor,
    embedding_service=embedding_service,
    vector_store=vector_store
)
```

### Extending with New Implementations

```python
from app.application.interfaces.document_processing import IEmbeddingService

class CustomEmbeddingService(IEmbeddingService):
    def embed_documents(self, texts):
        # Custom implementation
        return embeddings
    
    def embed_query(self, text):
        # Custom implementation  
        return embedding

# Use with existing system
custom_embedding = CustomEmbeddingService()
management_service = DocumentManagementService(
    document_processor=factory.create_document_processor(),
    embedding_service=custom_embedding,  # Custom implementation
    vector_store=factory.create_vector_store()
)
```

## ✅ Benefits

### 1. **Testability**
- Easy to mock individual components
- Unit tests can focus on single responsibilities
- Integration tests can verify service composition

### 2. **Maintainability**
- Clear separation of concerns
- Changes in one component don't affect others
- Easy to locate and fix bugs

### 3. **Extensibility**
- Add new implementations via interfaces
- No need to modify existing code
- Support multiple providers (e.g., different embedding services)

### 4. **Performance**
- Singleton pattern for shared resources
- Intelligent batching in embedding service
- Optimized resource utilization

### 5. **Flexibility**
- Services can be composed differently for different use cases
- Easy to swap implementations
- Configuration-driven service selection

## 🔄 Migration Path

### Phase 1: Parallel Implementation ✅
- New SOLID services available alongside legacy code
- No breaking changes to existing functionality
- Services accessible via `UnifiedServiceFactory`

### Phase 2: Gradual Migration
- Replace legacy service calls with factory-created services
- Update endpoints to use new architecture
- Maintain backward compatibility

### Phase 3: Legacy Cleanup
- Remove old monolithic services
- Clean up unused code
- Full migration to SOLID architecture

## 🧪 Testing

The architecture includes comprehensive testing:

```bash
# Run SOLID architecture tests
python test_document_processing_architecture.py
```

**Test Results:**
- ✅ Service Creation: All SOLID services created successfully
- ✅ Dependency Injection: Manual and factory-based DI working  
- ✅ Interface Compliance: All services implement interfaces correctly
- ✅ Application Compatibility: Existing dependencies still work

## 📋 Next Steps

1. **Complete RAGService Refactoring**: Apply same SOLID principles
2. **Resilient Processing**: Refactor job management and retry logic
3. **OpenAI Service**: Remove static methods, add dependency injection
4. **Error Handling**: Implement centralized error management
5. **Metrics & Monitoring**: Add comprehensive observability

## 📚 Additional Resources

- [SOLID Principles Explained](https://en.wikipedia.org/wiki/SOLID)
- [Clean Architecture by Robert Martin](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html)
- [Dependency Injection Patterns](https://martinfowler.com/articles/injection.html)
