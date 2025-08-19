```mermaid
flowchart TD
    %% Styling
    classDef frontend fill:#e1f5fe,stroke:#01579b,color:#000
    classDef api fill:#f3e5f5,stroke:#4a148c,color:#000
    classDef process fill:#e8f5e8,stroke:#1b5e20,color:#000
    classDef storage fill:#fff3e0,stroke:#e65100,color:#000
    classDef job fill:#f3e5f5,stroke:#6a1b9a,color:#000
    classDef error fill:#ffebee,stroke:#c62828,color:#000
    classDef decision fill:#ffecb3,stroke:#ff6f00,color:#000
    classDef user fill:#f0f4c3,stroke:#558b2f,color:#000

    %% Actor
    User([Administrator])
    class User user

    %% Frontend
    subgraph "Step 1: User Interface"
        DocUI["Document Manager UI"]
    end
    class DocUI frontend

    %% API Layer
    subgraph "Step 2: API Gateway"
        UploadAPI["POST /documents/upload"]
        JobTrackerAPI["GET /documents/upload/status/{job_id}"]
    end
    class UploadAPI,JobTrackerAPI api

    %% Job Management
    subgraph "Step 3: Async Job Management"
        JobCreator["Job Creation & File Validation"]
        JobQueue["Job Storage<br/>In-Memory Dictionary"]
        BackgroundTask["Background Task Runner"]
    end
    class JobCreator,JobQueue,BackgroundTask job

    %% Processing Pipeline
    subgraph "Step 4: Document Processing Pipeline (Per File)"
        direction LR
        ResilientService["Resilient Document Service"]
        subgraph "Document Processing"
            DocParser["Document Parser & Content Extractor"]
            ChunkCreator["Chunk Creator & Content Classifier"]
            EmbeddingCreator["Embeddings Creator<br/>Azure OpenAI"]
        end
        subgraph "Storage"
            VectorDB["Vector DB<br/>PostgreSQL + pgvector"]
            BlobStorage["File Storage<br/>Azure Blob"]
        end
        subgraph "Resilience System"
            LocalCache["Local Cache<br/>chunks, embeddings"]
            RetryQueue["Retry Queue<br/>File System"]
            DLQ["Dead Letter Queue<br/>File System"]
        end
    end
    class ResilientService,DocParser,ChunkCreator,EmbeddingCreator process
    class VectorDB,BlobStorage storage
    class LocalCache,RetryQueue,DLQ error

    %% Flow
    User --> |"1. Upload document(s)"| DocUI
    DocUI --> |"2. Request with files"| UploadAPI
    
    UploadAPI --> |"3. Generate Job ID"| JobCreator
    JobCreator --> |"4. Validate file type"| IsFileTypeValid{Valid file type?}
    IsFileTypeValid --> |"NO"| UploadAPI
    UploadAPI --> |"Error 400"| DocUI
    
    IsFileTypeValid --> |"YES"| JobQueue
    JobQueue --> |"5. Add job to queue"| BackgroundTask
    BackgroundTask --> |"6. Run in background"| ResilientService
    
    UploadAPI --> |"7. Return Job ID (202 Accepted)"| DocUI
    DocUI --> |"8. Query status periodically"| JobTrackerAPI
    JobTrackerAPI --> |"9. Read status"| JobQueue
    JobQueue --> |"10. Job status"| JobTrackerAPI
    JobTrackerAPI --> |"11. Status response"| DocUI

    ResilientService --> |"12. Process each file"| DocParser
    DocParser --> |"13. Extracted content"| ChunkCreator
    ChunkCreator --> |"14. Chunks"| EmbeddingCreator
    EmbeddingCreator --> |"15. Embeddings"| VectorDB
    ResilientService --> |"16. Upload original file"| BlobStorage

    %% Resilience Flow
    ResilientService -.-> |"Use/Save"| LocalCache
    ResilientService -.-> |"Processing error"| RetryQueue
    RetryQueue -.-> |"Retry later"| ResilientService
    RetryQueue -.-> |"Permanent failure"| DLQ
    
    class IsFileTypeValid decision
```

# 📥 Document Ingestion & Processing Pipeline

## 📝 General Overview

This diagram illustrates the complete flow of uploading, processing, and indexing documents in the Narada system, updated to reflect the current implementation. The process transforms educational documents into searchable vector representations to enable RAG (Retrieval-Augmented Generation) functionality.

## 🔢 Process Stages

### 1️⃣ **Document Upload**
- The **Administrator** uploads one or more documents through the **Document Manager** interface.
- The interface sends the files to the `POST /documents/upload` API endpoint.

### 2️⃣ **Job Creation and Initial Validation**
- The **API** receives the request and generates a unique **Job ID**.
- A **quick validation** of the file type is performed (e.g., .pdf, .docx). If a file is invalid, the entire job is rejected with an error.
- A job is created and added to an **internal queue** (an in-memory dictionary) with "processing" status.
- The API immediately returns a `202 Accepted` response containing the **Job ID**, allowing the interface to track progress without waiting for completion.

### 3️⃣ **Asynchronous Background Processing**
- A **background task** is started for the created job.
- The task iterates through each file and invokes the **Resilient Document Processing Service**.

### 4️⃣ **Document Processing Pipeline**
This pipeline runs for each file:
- **Document Parser**: Extracts text, tables, formulas, and structure from the document.
- **Chunk Creator**: Segments the extracted content into logical units (chunks) and classifies them (text, table, etc.).
- **Embeddings Creator**: Generates vectors (embeddings) for each chunk using **Azure OpenAI**.
- **Vector Storage**: Saves chunks and embeddings in the **PostgreSQL with pgvector** database.
- **Original File Storage**: Uploads the original document to **Azure Blob Storage** for archiving and reference.

### 5️⃣ **Resilience and Optimization**
- **Local Cache**: The service uses a file system cache to store intermediate results (chunks, embeddings), avoiding unnecessary reprocessing.
- **Retry Queue**: If a file processing fails (e.g., network error when contacting Azure), the job is saved in a retry queue on the file system.
- **Dead Letter Queue (DLQ)**: If a job fails repeatedly, it is moved to the DLQ for manual analysis.

### 6️⃣ **Job Monitoring**
- The **interface** uses the **Job ID** to periodically query the `GET /documents/upload/status/{job_id}` endpoint.
- The **API** reads the current job status from the internal queue and returns the progress (number of files processed, errors, final status).
- When all files are processed, the job status is updated to "completed" or "failed".

## 🔍 Key Decision Points

1. **File Type Validation**: Synchronous decision at the beginning of the process. A single invalid file cancels the entire batch.
2. **Processing Error Handling**: Asynchronous decisions made by the `ResilientDocumentService`. An error can lead to an automatic retry or movement to the DLQ.
3. **Cache Utilization**: The service checks if a document has been processed before to save time and resources.
