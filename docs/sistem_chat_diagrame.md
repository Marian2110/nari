# Implementarea Sistemului de Chat - Diagrama de Flux

```mermaid
flowchart TD
    A[Întrebare Utilizator] --> B[Endpoint Chat API]
    B --> C{Sesiune nouă?}
    C -- DA --> D[Creare sesiune nouă]
    C -- NU --> E[Încărcare istoric conversație]
    
    D --> F[Detectare limbă]
    E --> F
    
    F --> G[Procesare Cross-Lingual]
    G --> H[Generare variante interogare]
    H --> I[Căutare în Vector Store]
    
    I --> J{Context suficient?}
    J -- DA --> K[Construire prompt îmbogățit]
    J -- NU --> L[Reîncercare cu query reformulat]
    
    L --> M{Context găsit?}
    M -- DA --> K
    M -- NU --> N[Nu am informații suficiente]
    
    K --> O[Trimitere prompt la LLM]
    O --> P[Streaming răspuns]
    N --> P
    
    P --> Q[Salvare în istoric]
    Q --> R[Returnare răspuns + surse]
```

# Arhitectura Componentelor RAG

```mermaid
flowchart LR
    subgraph "API Layer"
        A[Chat Endpoint]
        B[Sessions Endpoint]
    end
    
    subgraph "Application Layer"
        C[RAG Service]
        D[Cross-Lingual Service]
        E[Personas Service]
        F[OpenAI Service]
    end
    
    subgraph "Infrastructure Layer"
        G[Vector Store]
        H[Cache Redis]
        I[Translation Service]
        J[Azure OpenAI]
    end
    
    A --> C
    A --> E
    A --> F
    
    C --> D
    C --> G
    D --> I
    D --> H
    
    F --> J
```

# Procesare Cross-Lingvală

```mermaid
flowchart TD
    A[Interogare Utilizator] --> B[Detectare Limbă]
    B --> C{Limbă detectată}
    
    C -- Română --> D[Creare query original RO]
    C -- Engleză --> E[Creare query original EN]
    C -- Mixt/Necunoscut --> F[Creare ambele variante]
    
    D --> G[Traducere în EN]
    E --> H[Traducere în RO]
    F --> G
    F --> H
    
    G --> I[Variantă tradusă cu greutate 0.95]
    H --> J[Variantă tradusă cu greutate 0.95]
    
    I --> K[Combinare rezultate]
    J --> K
    
    K --> L[Dedublare și sortare]
    L --> M[Rezultate finale]
```
