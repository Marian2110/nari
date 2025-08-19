```mermaid
flowchart TD
    %% Styling
    classDef frontend fill:#e1f5fe,stroke:#01579b,color:#000
    classDef api fill:#f3e5f5,stroke:#4a148c,color:#000
    classDef rag fill:#e8f5e8,stroke:#1b5e20,color:#000
    classDef llm fill:#fff3e0,stroke:#e65100,color:#000
    classDef storage fill:#f3e5f5,stroke:#6a1b9a,color:#000
    classDef persona fill:#fce4ec,stroke:#880e4f,color:#000
    classDef process fill:#f1f8e9,stroke:#33691e,color:#000
    classDef decision fill:#ffecb3,stroke:#ff6f00,color:#000
    classDef user fill:#f0f4c3,stroke:#558b2f,color:#000

    %% Actor
    User([User])
    class User user

    %% Main flow organized by stages
    subgraph "Step 1: User Interface"
        ChatUI["Chat Interface"]
        PersonaSelector["Role Selector<br/>Student/Teacher/Parent"]
    end
    class ChatUI,PersonaSelector frontend

    subgraph "Step 2: API & Session Management"
        API["FastAPI Endpoint"]
        SessionManager["Session Manager"]
        RedisCache["Session Cache<br/>(Redis)"]
    end
    class API,SessionManager api
    class RedisCache storage

    subgraph "Step 3: Query Processing"
        QueryProcessor["Query Analyzer"]
        QueryExpander["Query Expander"]
    end
    class QueryProcessor,QueryExpander process

    subgraph "Step 4: RAG System"
        VectorSearch["Vector Search<br/>(PostgreSQL + pgvector)"]
        RelevanceFilter["Relevance Filter<br/>(Threshold: 0.55)"]
        SourceRanker["Source Ranker"]
        RelevanceCheck{"Relevant context<br/>exists?"}
        ContextBuilder["Context Builder<br/>(Max 3000 tokens)"]
    end
    class VectorSearch,RelevanceFilter,SourceRanker,ContextBuilder rag
    class RelevanceCheck decision

    subgraph "Step 5: Response Personalization"
        PersonaService["Personalization Service"]
        subgraph "User Profiles"
            ElevProfile["Student Profile<br/>Simple language, examples"]
            ProfesorProfile["Teacher Profile<br/>Pedagogical terms"]
            ParinteProfile["Parent Profile<br/>Practical guides"]
        end
    end
    class PersonaService,ElevProfile,ProfesorProfile,ParinteProfile persona

    subgraph "Step 6: Response Generation"
        PromptBuilder["Prompt Builder"]
        AzureOpenAI["Azure OpenAI<br/>(GPT-4)"]
        ResponseHandler["Response Handler"]
        NoContextResponse["Default Response<br/>No Context"]
    end
    class PromptBuilder,AzureOpenAI,ResponseHandler,NoContextResponse llm

    subgraph "Step 7: Persistence"
        ChatHistory["Conversation History<br/>(PostgreSQL)"]
    end
    class ChatHistory storage

    %% Conversation flow
    User --> |"1. Sends question"| ChatUI
    ChatUI --> |"Sets role"| PersonaSelector
    
    ChatUI --> |"2. HTTP Request"| API
    API --> |"3. Get/create session"| SessionManager
    SessionManager <--> |"Session cache"| RedisCache
    PersonaSelector --> |"User role"| SessionManager
    
    API --> |"4. Original query"| QueryProcessor
    SessionManager --> |"Session context"| QueryProcessor
    QueryProcessor --> |"5. Query enrichment"| QueryExpander
    
    QueryExpander --> |"6. Enriched query"| VectorSearch
    VectorSearch --> |"7. Similar results"| RelevanceFilter
    RelevanceFilter --> |"8. Filtered results"| SourceRanker
    SourceRanker --> |"9. Ranked sources"| RelevanceCheck
    
    RelevanceCheck --> |"YES"| ContextBuilder
    RelevanceCheck --> |"NO"| NoContextResponse
    
    ContextBuilder --> |"10. Document context"| PromptBuilder
    SessionManager --> |"User role"| PersonaService
    PersonaService --> |"11. Personalized instructions"| PromptBuilder
    QueryProcessor --> |"Original query"| PromptBuilder
    
    PromptBuilder --> |"12. Complete prompt"| AzureOpenAI
    AzureOpenAI --> |"13. Generated response"| ResponseHandler
    NoContextResponse --> |"Fallback response"| ResponseHandler
    
    ResponseHandler --> |"14. Response"| ChatUI
    ResponseHandler --> |"15. Save conversation"| ChatHistory
    ChatUI --> |"16. Display response"| User
```

# 🔄 Conversational & RAG (Retrieval-Augmented Generation) Process

## 📝 General Overview

This diagram illustrates the complete flow of a conversation in the Narada system, structured in clear stages, from the user submitting a question to generating a personalized response. The process uses RAG (Retrieval-Augmented Generation) technology to enhance language model responses with accurate information from educational documents.

## 🔢 Process Stages

### 1️⃣ **User Interface**
- The **User** enters a question or request in the **Chat Interface**
- A **Role Selector** allows the user to choose their profile (Student, Teacher, Parent)
- The chosen role influences how responses will be formulated

### 2️⃣ **API & Session Management**
- The **FastAPI Endpoint** receives the HTTP request
- The **Session Manager** handles the conversation context:
  - Creates or retrieves existing sessions
  - Stores user information in **Redis Cache**
  - Maintains conversation history for context

### 3️⃣ **Query Processing**
- The **Query Analyzer** determines the intent and subject of the question
- The **Query Expander** enriches the question for more efficient searching:
  - Adds relevant educational terms
  - Reformulates for better semantic search
  - Integrates context from previous questions

### 4️⃣ **RAG (Retrieval-Augmented Generation) System**
- **Vector Search** identifies relevant documents using **PostgreSQL with pgvector**
- **Relevance Filter** eliminates results below the similarity threshold (0.55)
- **Source Ranker** prioritizes documents by relevance
- **Relevance Check** determines if there is enough context for an answer:
  - If YES: The process continues with context building
  - If NO: A predefined response for lack of information is used
- **Context Builder** selects and combines the most relevant fragments (max 3000 tokens)

### 5️⃣ **Response Personalization**
- **Personalization Service** adapts content based on the user's role:
  - **Student Profile**: Accessible language, simple explanations, concrete examples
  - **Teacher Profile**: Specialized terminology, teaching methodologies, pedagogical concepts
  - **Parent Profile**: Practical information, support recommendations, educational progress

### 6️⃣ **Response Generation**
- **Prompt Builder** integrates:
  - Context from relevant documents
  - Personalized instructions according to role
  - Original question and conversation history
- **Azure OpenAI (GPT-4)** generates the response based on the complete prompt
- **Response Handler** formats the response for display

### 7️⃣ **Persistence**
- The conversation is saved in the **PostgreSQL Database**
- Session information is updated in the **Redis Cache**
- The response is presented to the user in the chat interface

## 🔍 Key Decision Points

1. **Context Relevance Check**:
   - The system decides if the information found is relevant enough (score > 0.55)
   - If there isn't sufficient context, a standard response is provided that invites reformulation

2. **Role-Based Personalization**:
   - Adaptation of complexity level, vocabulary, and formatting
   - Each profile has specific instructions for the language model

3. **Context Optimization**:
   - Limiting context to 3000 tokens for efficiency and cost
   - Prioritizing fragments with higher relevance scores
