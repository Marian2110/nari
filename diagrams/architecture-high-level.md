# 🏗️ Narada - Arhitectură High-Level

```mermaid
graph TB
    subgraph "🌐 Frontend Layer"
        UI[Vue.js + TypeScript<br/>Interfață Utilizator]
        Chat[Chat Interface<br/>Conversații]
        Admin[Admin Dashboard<br/>Management]
        DocMgr[Document Manager<br/>Încărcare Fișiere]
    end

    subgraph "⚡ API Gateway"
        API[FastAPI Backend<br/>REST + Streaming]
    end

    subgraph "🧠 Application Layer"
        RAG[RAG Service<br/>Retrieval-Augmented Generation]
        DocProc[Document Processing<br/>Docling + Embedding]
        ChatSvc[Chat Service<br/>Conversații + Istoric]
        PersonaSvc[Persona Service<br/>Elev/Profesor/Părinte]
    end

    subgraph "🔗 Integration Layer"
        LLM[Azure OpenAI<br/>GPT-4 + Embeddings]
        VectorDB[PostgreSQL + pgvector<br/>Vector Database]
        BlobStore[Azure Blob Storage<br/>Document Storage]
        Cache[Redis Cache<br/>Session + Performance]
    end

    subgraph "☁️ Azure Infrastructure"
        ContainerApps[Azure Container Apps<br/>Scalable Hosting]
        KeyVault[Azure Key Vault<br/>Secrets Management]
        PostgresDB[PostgreSQL Flexible Server<br/>Managed Database]
        RedisCache[Azure Cache for Redis<br/>Managed Cache]
        DevOps[Azure DevOps<br/>CI/CD Pipeline]
    end

    %% Frontend connections
    UI --> Chat
    UI --> Admin  
    UI --> DocMgr

    %% API connections
    Chat --> API
    Admin --> API
    DocMgr --> API

    %% Application layer connections
    API --> RAG
    API --> DocProc
    API --> ChatSvc
    API --> PersonaSvc

    %% Integration connections
    RAG --> LLM
    RAG --> VectorDB
    DocProc --> LLM
    DocProc --> BlobStore
    ChatSvc --> VectorDB
    ChatSvc --> Cache
    PersonaSvc --> Cache

    %% Infrastructure connections
    API --> ContainerApps
    VectorDB --> PostgresDB
    Cache --> RedisCache
    BlobStore --> ContainerApps
    LLM --> ContainerApps
    
    %% DevOps connections
    DevOps --> ContainerApps
    DevOps --> KeyVault

    %% Styling
    classDef frontend fill:#e1f5fe,stroke:#01579b,color:#000
    classDef api fill:#f3e5f5,stroke:#4a148c,color:#000
    classDef app fill:#e8f5e8,stroke:#1b5e20,color:#000
    classDef integration fill:#fff3e0,stroke:#e65100,color:#000
    classDef azure fill:#e3f2fd,stroke:#0277bd,color:#000

    class UI,Chat,Admin,DocMgr frontend
    class API api
    class RAG,DocProc,ChatSvc,PersonaSvc app
    class LLM,VectorDB,BlobStore,Cache integration
    class ContainerApps,KeyVault,PostgresDB,RedisCache,DevOps azure
```

## 📋 Componentele Principale

### 🌐 **Frontend Layer**
- **Vue.js + TypeScript**: Interfață modernă și reactivă
- **Chat Interface**: Conversații în timp real cu streaming
- **Admin Dashboard**: Monitorizare și management
- **Document Manager**: Încărcare și administrare documente

### ⚡ **API Gateway**
- **FastAPI Backend**: API REST cu suport pentru streaming
- **Authentication & Authorization**: Securitate și control acces
- **Rate Limiting & Validation**: Protecție și validare

### 🧠 **Application Layer**
- **RAG Service**: Retrieval-Augmented Generation pentru răspunsuri contextuale
- **Document Processing**: Procesare avansată cu Docling (tabele, formule, layout)
- **Chat Service**: Gestionare conversații și istoric
- **Persona Service**: Adaptare conținut pentru Elev/Profesor/Părinte

### 🔗 **Integration Layer**
- **Azure OpenAI**: GPT-4 pentru conversații + Embeddings pentru search
- **PostgreSQL + pgvector**: Vector database pentru similarity search
- **Azure Blob Storage**: Stocare sigură documente originale
- **Redis Cache**: Cache pentru sesiuni și performanță

### ☁️ **Azure Infrastructure**
- **Container Apps**: Hosting scalabil și managed
- **Key Vault**: Management securizat secrets
- **Managed Databases**: PostgreSQL și Redis în cloud
- **DevOps Pipeline**: CI/CD automatizat

## 🎯 **Caracteristici Cheie**
- **Scalabilitate**: Auto-scaling pe baza traficului
- **Securitate**: Secrets management și network isolation
- **Performanță**: Caching multi-layer și optimizări
- **Monitoring**: Health checks și metrici comprehensive
- **Resilience**: Retry mechanisms și error handling
