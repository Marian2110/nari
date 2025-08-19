# 🚀 Narada - Deployment Architecture

```mermaid
flowchart TD
    %% Styling
    classDef container fill:#e1f5fe,stroke:#0288d1,color:#000
    classDef database fill:#e8f5e9,stroke:#2e7d32,color:#000
    classDef cache fill:#fff3e0,stroke:#ff6f00,color:#000
    classDef storage fill:#f3e5f5,stroke:#6a1b9a,color:#000
    classDef service fill:#f9fbe7,stroke:#827717,color:#000

    %% Main Application Components
    Backend["Backend API<br/><b>Azure Container App</b>"]
    Frontend["Frontend<br/><b>Azure Container App</b>"]

    %% External Services
    PostgreSQL["PostgreSQL<br/><b>Flexible Server</b>"]
    Redis["Redis Cache<br/><b>Azure Cache for Redis</b>"]
    OpenAI["Azure OpenAI<br/><b>Cognitive Services</b><br/>GPT-4.1-mini"]
    Embeddings["Azure OpenAI<br/><b>Embeddings Service</b><br/>text-embedding-3-small"]
    BlobStorage["Blob Storage<br/><b>Azure Storage Account</b>"]
    KeyVault["Key Vault<br/><b>Azure Key Vault</b>"]

    %% Connections
    Frontend -->|"HTTP/HTTPS"|Backend
    Backend -->|"Vector Search<br/>Session Storage"|PostgreSQL
    Backend -->|"Session Cache"|Redis
    Backend -->|"Chat Completion"|OpenAI
    Backend -->|"Vector Embeddings"|Embeddings
    Backend -->|"Document Storage"|BlobStorage
    Backend -->|"Secrets"|KeyVault

    %% Classification
    class Backend,Frontend container
    class PostgreSQL database
    class Redis cache
    class BlobStorage storage
    class OpenAI,Embeddings,KeyVault service
```

## 📋 Core Components

### 📱 **Application Components**

- **Backend API**
  - **Azure Service**: Container App

- **Frontend**
  - **Azure Service**: Container App

### 🗄️ **Database & Storage**

- **PostgreSQL**
  - **Azure Service**: PostgreSQL Flexible Server
  - **Usage**: Vector database (pgvector), session storage, conversation history

- **Redis Cache**
  - **Azure Service**: Azure Cache for Redis
  - **Usage**: Session caching, performance optimization

- **Blob Storage**
  - **Azure Service**: Azure Storage Account
  - **Usage**: Original document storage
  - **Access**: Via backend service

### 🔌 **External Services**

- **Azure OpenAI - Chat**
  - **Azure Service**: Cognitive Services
  - **Model**: GPT-4.1-mini
  - **Usage**: Chat response generation

- **Azure OpenAI - Embeddings**
  - **Azure Service**: Cognitive Services
  - **Model**: text-embedding-3-small
  - **Usage**: Vector embeddings for document similarity search

- **Key Vault**
  - **Azure Service**: Azure Key Vault
  - **Usage**: Securely stores API keys and credentials
