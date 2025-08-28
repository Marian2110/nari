# Diagrame pentru Sistemul de Procesare Documente

## Fluxul General de Procesare a Documentelor

```mermaid
flowchart TD
    A[Upload Document] --> B[Endpoint /documents/upload]
    B --> C[ResilientDocumentService]
    C --> D{Este în cache?}
    
    D -- DA --> E[Returnează din cache]
    D -- NU --> F[DocumentProcessingService]
    
    F --> G[Setup Docling Converter]
    G --> H[Procesare document în chunks]
    
    H --> I[Pentru fiecare chunk]
    I --> J[Extragere text]
    I --> K[Extragere metadata]
    I --> L[Analiză tip conținut]
    
    J & K & L --> M[Construire chunk cu metadata]
    M --> N[Vectorizare cu Azure OpenAI]
    N --> O[Salvare în PostgresVectorStore]
    
    O --> P[Upload original în Blob Storage]
    P --> Q[Marcare job ca finalizat]
    
    E & Q --> R[Returnare rezultat procesare]
```

## Arhitectura Sistemului de Document Processing

```mermaid
flowchart LR
    subgraph "API Layer"
        A[Documents Endpoint]
        Z[Admin Dashboard]
    end
    
    subgraph "Application Layer"
        B[ResilientDocumentService]
        C[DocumentProcessingService]
        D[JobProcessingFactory]
    end
    
    subgraph "Infrastructure Layer"
        E[PostgresVectorStore]
        F[Azure OpenAI]
        G[Azure Blob Storage]
        H[Redis Cache]
    end
    
    A --> B
    Z --> B
    B --> C
    B --> D
    
    C --> E
    C --> F
    C --> G
    D --> H
```

## Procesul de Chunking și Extragere

```mermaid
flowchart TD
    A[Document Original] --> B[Docling Converter]
    B --> C[Document Procesat]
    
    C --> D[Împărțire în Chunks]
    
    D --> E[Chunk 1]
    D --> F[Chunk 2]
    D --> G[Chunk n]
    
    E & F & G --> H{Analiză tip conținut}
    
    H -- Text --> I[Chunk tip text]
    H -- Tabel --> J[Chunk tip tabel]
    H -- Formulă --> K[Chunk tip formulă]
    H -- Figură --> L[Chunk tip figură]
    H -- Header --> M[Chunk tip header]
    
    I & J & K & L & M --> N[Extragere metadate]
    N --> O[Construire context îmbogățit]
    O --> P[Vectorizare]
    P --> Q[Stocare în Vector DB]
```

## Mecanismul de Reziliență

```mermaid
flowchart TD
    A[Job Processing Request] --> B{Încercare procesare}
    B -- Succes --> C[Salvare rezultat în cache]
    B -- Eșec --> D{Retry < MaxRetries?}
    
    D -- DA --> E[Incrementare contor retry]
    D -- NU --> F[Mutare în Dead Letter Queue]
    
    E --> G[Reprogramare job]
    G --> B
    
    F --> H[Notificare admin]
    C --> I[Job finalizat cu succes]
```

## Fluxul de Căutare în Documente

```mermaid
flowchart LR
    A[Query Utilizator] --> B[RAG Service]
    B --> C[DocumentQueryService]
    C --> D[Vectorizare Query]
    D --> E[Căutare în PostgresVectorStore]
    
    E --> F[Filtrare după tip conținut]
    F --> G[Extragere top k rezultate]
    G --> H[Adăugare context la rezultate]
    
    H --> I[Returnare rezultate îmbogățite]
    I --> J[Construire prompt pentru LLM]
```

## Fluxul Administrativ

```mermaid
flowchart TD
    A[Admin Dashboard] --> B{Acțiune admin}
    
    B -- Vizualizare statistici --> C[Get processing stats]
    B -- Curățare cache --> D[Cleanup old cache]
    B -- Retry queue --> E[Process retry queue]
    B -- Monitorizare cozi --> F[Get queue status]
    
    C & D & E & F --> G[Actualizare dashboard]
```
