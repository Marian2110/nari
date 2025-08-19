# 📥 Narada - Pipeline de Ingestie Date

```mermaid
flowchart TD
    subgraph "📤 Upload Interface"
        UI[Document Manager UI<br/>Vue.js Interface]
        Upload[File Upload<br/>Drag & Drop / Select]
    end

    subgraph "⚡ API Processing"
        Validate[File Validation<br/>Type, Size, Format]
        JobQueue[Background Job<br/>Non-blocking Processing]
        JobTracker[Job Status Tracker<br/>Real-time Updates]
    end

    subgraph "🔧 Document Processing Pipeline"
        DocExtract[Docling Document Processor<br/>Advanced Layout Analysis]
        
        subgraph "📊 Content Analysis"
            TextExtract[Text Extraction<br/>OCR + Structure]
            TableExtract[Table Detection<br/>Structure Preservation]
            FormulaExtract[Formula Detection<br/>Mathematical Content]
            ImageExtract[Figure Extraction<br/>Visual Elements]
        end
        
        ChunkSplit[Intelligent Chunking<br/>Context-Aware Splitting]
        ContentClassify[Content Classification<br/>Text/Table/Formula/Figure]
    end

    subgraph "🔗 Embedding Generation"
        EmbedService[Azure OpenAI Embeddings<br/>text-embedding-3-small]
        BatchOptim[Batch Optimization<br/>Efficient API Usage]
        EmbedCache[Embedding Cache<br/>Redis Performance Layer]
    end

    subgraph "💾 Storage Layer"
        VectorStore[(PostgreSQL + pgvector<br/>Vector Database)]
        BlobStorage[(Azure Blob Storage<br/>Original Documents)]
        MetadataStore[(Document Metadata<br/>PostgreSQL Tables)]
    end

    subgraph "🔄 Resilience System"
        RetryQueue[Retry Queue<br/>Failed Jobs Recovery]
        DLQ[Dead Letter Queue<br/>Permanent Failures]
        CacheLayer[File System Cache<br/>Processing Optimization]
    end

    %% Main flow
    UI --> Upload
    Upload --> Validate
    Validate --> JobQueue
    JobQueue --> JobTracker
    
    JobQueue --> DocExtract
    DocExtract --> TextExtract
    DocExtract --> TableExtract  
    DocExtract --> FormulaExtract
    DocExtract --> ImageExtract
    
    TextExtract --> ChunkSplit
    TableExtract --> ChunkSplit
    FormulaExtract --> ChunkSplit
    ImageExtract --> ChunkSplit
    
    ChunkSplit --> ContentClassify
    ContentClassify --> EmbedService
    
    EmbedService --> BatchOptim
    BatchOptim --> EmbedCache
    EmbedCache --> VectorStore
    
    %% Storage operations
    DocExtract --> BlobStorage
    ContentClassify --> MetadataStore
    VectorStore -.-> MetadataStore
    
    %% Error handling
    DocExtract -.-> RetryQueue
    EmbedService -.-> RetryQueue
    RetryQueue --> DocExtract
    RetryQueue -.-> DLQ
    
    %% Cache operations
    DocExtract -.-> CacheLayer
    EmbedService -.-> CacheLayer
    
    %% Status updates
    JobTracker -.-> UI
    RetryQueue -.-> JobTracker
    DLQ -.-> JobTracker

    %% Styling
    classDef ui fill:#e1f5fe,stroke:#01579b,color:#000
    classDef api fill:#f3e5f5,stroke:#4a148c,color:#000
    classDef processing fill:#e8f5e8,stroke:#1b5e20,color:#000
    classDef embedding fill:#fff3e0,stroke:#e65100,color:#000
    classDef storage fill:#f3e5f5,stroke:#6a1b9a,color:#000
    classDef resilience fill:#ffebee,stroke:#c62828,color:#000

    class UI,Upload ui
    class Validate,JobQueue,JobTracker api
    class DocExtract,TextExtract,TableExtract,FormulaExtract,ImageExtract,ChunkSplit,ContentClassify processing
    class EmbedService,BatchOptim,EmbedCache embedding
    class VectorStore,BlobStorage,MetadataStore storage
    class RetryQueue,DLQ,CacheLayer resilience
```

## 📋 Procesul de Ingestie - Pas cu Pas

### 1️⃣ **Upload & Validation**
- **Format Support**: PDF, DOCX, XLSX, PPTX, HTML, MD
- **Size Validation**: Limite configurabile pentru fișiere
- **Type Detection**: Validare automată format și conținut
- **Background Processing**: Upload non-blocking cu job tracking

### 2️⃣ **Document Processing (Docling)**
- **Advanced Layout Analysis**: Detectare automată structură document
- **Multi-content Extraction**: Text, tabele, formule matematice, figuri
- **OCR Integration**: Procesare documente scanate
- **Structure Preservation**: Menținere ierarhie și context

### 3️⃣ **Intelligent Chunking**
- **Context-Aware Splitting**: Împărțire inteligentă păstrând contextul
- **Content Type Classification**: Diferențiere text/tabel/formulă/figură
- **Hierarchical Information**: Păstrare informații despre secțiuni și pagini
- **Optimal Size**: Chunks optimizate pentru embedding și retrieval

### 4️⃣ **Embedding Generation**
- **Azure OpenAI Integration**: text-embedding-3-small model
- **Batch Optimization**: Procesare eficientă în lot pentru costuri reduse
- **Cache Layer**: Redis pentru evitarea regenerării embeddings
- **Error Handling**: Retry cu back-off pentru API failures

### 5️⃣ **Storage Strategy**
- **Vector Database**: PostgreSQL cu pgvector pentru similarity search
- **Document Archive**: Azure Blob Storage pentru documente originale
- **Metadata Store**: Informații structurate despre documente și chunks
- **Indexing**: Indices optimizate pentru căutări rapide

### 6️⃣ **Resilience & Recovery**
- **Retry Queue**: Recuperare automată pentru job-uri eșuate
- **Dead Letter Queue**: Analiza și management pentru eșecuri permanente  
- **File System Cache**: Optimizare performanță prin cache local
- **Health Monitoring**: Metrici și alerting pentru pipeline health

## 🎯 **Caracteristici Avansate**

### ⚡ **Performance Features**
- **Parallel Processing**: Multiple documente simultane
- **Incremental Processing**: Doar conținut nou sau modificat
- **Smart Caching**: Cache la toate nivelurile pentru speed
- **Batch Operations**: Optimizare costuri API calls

### 🛡️ **Resilience Features**
- **Fault Tolerance**: Continuare procesare la eșecuri parțiale
- **Automatic Recovery**: Restart automat job-uri întrerupte
- **Data Consistency**: Tranzacții pentru consistență date
- **Monitoring Dashboard**: Vizualizare real-time status pipeline
