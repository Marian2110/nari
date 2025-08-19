# 💬 Narada - Pipeline Chat & RAG

```mermaid
flowchart TD
    subgraph "🎯 User Interface"
        ChatUI[Chat Interface<br/>Vue.js + Streaming]
        PersonaSelect[Persona Selection<br/>Elev/Profesor/Părinte]
        HistoryUI[Chat History<br/>Session Management]
    end

    subgraph "⚡ API Gateway"
        ChatAPI[Chat API Endpoint<br/>FastAPI + WebSocket]
        SessionMgr[Session Manager<br/>User Context]
        InputValidation[Input Validation<br/>Safety & Format]
    end

    subgraph "🧠 RAG Processing Engine"
        QueryAnalysis[Query Analysis<br/>Intent & Context Detection]
        
        subgraph "🔍 Information Retrieval"
            QueryEnhance[Query Enhancement<br/>Context + History Integration]
            VectorSearch[Vector Similarity Search<br/>PostgreSQL + pgvector]
            ContextFilter[Context Filtering<br/>Relevance + Quality Scoring]
            SourceRanking[Source Ranking<br/>Confidence-based Selection]
        end
        
        PromptBuilder[Prompt Construction<br/>System + Context + History]
        SafetyFilter[Safety & Content Filter<br/>Educational Guidelines]
    end

    subgraph "🤖 LLM Integration"
        AzureOpenAI[Azure OpenAI<br/>GPT-4 Turbo]
        StreamingResp[Streaming Response<br/>Real-time Generation]
        ResponseValidation[Response Validation<br/>Quality & Safety Check]
    end

    subgraph "💾 Persistence Layer"
        ChatHistory[(Chat History<br/>PostgreSQL)]
        SessionCache[(Session Cache<br/>Redis)]
        ResponseSources[(Source Citations<br/>Document References)]
    end

    subgraph "📊 Persona Adaptation"
        PersonaService[Persona Service<br/>Content Adaptation]
        
        subgraph "👥 Persona Profiles"
            ElevProfile[Elev Profile<br/>Simplified Language]
            ProfesorProfile[Profesor Profile<br/>Pedagogical Focus]
            ParinteProfile[Părinte Profile<br/>Guidance & Support]
        end
    end

    subgraph "🔄 Feedback & Learning"
        ResponseTracking[Response Tracking<br/>Quality Metrics]
        UserFeedback[User Feedback<br/>Implicit & Explicit]
        ContextLearning[Context Learning<br/>Session Improvements]
    end

    %% Main chat flow
    ChatUI --> ChatAPI
    PersonaSelect --> SessionMgr
    HistoryUI --> SessionMgr
    
    ChatAPI --> InputValidation
    InputValidation --> QueryAnalysis
    SessionMgr --> QueryAnalysis
    
    %% RAG processing flow
    QueryAnalysis --> QueryEnhance
    QueryEnhance --> VectorSearch
    VectorSearch --> ContextFilter
    ContextFilter --> SourceRanking
    
    SourceRanking --> PromptBuilder
    QueryAnalysis --> PromptBuilder
    SessionMgr -.-> PromptBuilder
    
    %% Persona integration
    SessionMgr --> PersonaService
    PersonaService --> ElevProfile
    PersonaService --> ProfesorProfile
    PersonaService --> ParinteProfile
    
    PersonaService --> PromptBuilder
    PersonaService --> SafetyFilter
    
    %% LLM processing
    PromptBuilder --> SafetyFilter
    SafetyFilter --> AzureOpenAI
    AzureOpenAI --> StreamingResp
    StreamingResp --> ResponseValidation
    
    %% Response delivery
    ResponseValidation --> ChatUI
    StreamingResp -.-> ChatUI
    
    %% Persistence
    QueryAnalysis --> ChatHistory
    ResponseValidation --> ChatHistory
    SourceRanking --> ResponseSources
    SessionMgr --> SessionCache
    
    %% Feedback loop
    ChatUI --> UserFeedback
    ResponseValidation --> ResponseTracking
    UserFeedback --> ContextLearning
    ResponseTracking --> ContextLearning
    ContextLearning -.-> QueryEnhance

    %% No-context handling
    ContextFilter -.-> NoContextResponse[No Context Response<br/>Fallback Message]
    NoContextResponse -.-> ChatUI

    %% Styling
    classDef ui fill:#e1f5fe,stroke:#01579b,color:#000
    classDef api fill:#f3e5f5,stroke:#4a148c,color:#000
    classDef rag fill:#e8f5e8,stroke:#1b5e20,color:#000
    classDef llm fill:#fff3e0,stroke:#e65100,color:#000
    classDef storage fill:#f3e5f5,stroke:#6a1b9a,color:#000
    classDef persona fill:#fce4ec,stroke:#880e4f,color:#000
    classDef feedback fill:#f1f8e9,stroke:#33691e,color:#000
    classDef fallback fill:#ffebee,stroke:#c62828,color:#000

    class ChatUI,PersonaSelect,HistoryUI ui
    class ChatAPI,SessionMgr,InputValidation api
    class QueryAnalysis,QueryEnhance,VectorSearch,ContextFilter,SourceRanking,PromptBuilder,SafetyFilter rag
    class AzureOpenAI,StreamingResp,ResponseValidation llm
    class ChatHistory,SessionCache,ResponseSources storage
    class PersonaService,ElevProfile,ProfesorProfile,ParinteProfile persona
    class ResponseTracking,UserFeedback,ContextLearning feedback
    class NoContextResponse fallback
```

## 📋 Procesul Chat & RAG - Pas cu Pas

### 1️⃣ **User Interaction**
- **Chat Interface**: Interfață modernă cu streaming real-time
- **Persona Selection**: Adaptare automată pentru Elev/Profesor/Părinte
- **Session Management**: Continuitatea conversațiilor și context
- **History Access**: Vizualizare și reluare conversații anterioare

### 2️⃣ **Query Processing**
- **Input Validation**: Verificare format și filtrare conținut inadecvat
- **Query Analysis**: Detectare intent și analiza contextului
- **Session Context**: Integrare istoric conversație pentru continuitate
- **Safety Filtering**: Aplicare ghiduri educaționale și securitate

### 3️⃣ **RAG Information Retrieval**
- **Query Enhancement**: Îmbogățire query cu context istoric
- **Vector Search**: Căutare semantică în PostgreSQL + pgvector
- **Context Filtering**: Filtrare relevanță cu scoruri de încredere
- **Source Ranking**: Clasificare surse pe bază de calitate și relevanță

### 4️⃣ **Persona Adaptation**
- **Elev Profile**: Limbaj simplificat, exemple practice, încurajare
- **Profesor Profile**: Focus pedagogic, metodologii, resurse didactice  
- **Părinte Profile**: Ghiduri suport, progres copil, comunicare
- **Dynamic Adjustment**: Adaptare automată stil și conținut

### 5️⃣ **LLM Generation**
- **Prompt Construction**: Combinare system prompt + context + istoric
- **Azure OpenAI Integration**: GPT-4 Turbo pentru generare răspuns
- **Streaming Response**: Afișare progresivă pentru UX îmbunătățit
- **Response Validation**: Verificare calitate și aderență la ghiduri

### 6️⃣ **Response Delivery & Persistence**
- **Real-time Streaming**: Afișare progresivă răspuns utilizator
- **Source Citations**: Referințe automate la documente folosite
- **Chat History**: Salvare conversație pentru continuitate
- **Session Caching**: Redis pentru performanță și context rapid

### 7️⃣ **Feedback & Learning**
- **Response Tracking**: Metrici calitate și engagement
- **User Feedback**: Colectare feedback implicit și explicit
- **Context Learning**: Îmbunătățire continuă pe bază de feedback
- **Quality Optimization**: Ajustare algoritmi pe bază de rezultate

## 🎯 **Caracteristici Avansate**

### 🔍 **Smart RAG Features**
- **Context-Aware Search**: Înțelegere nuanțe și context educational
- **Multi-Source Integration**: Combinare informații din multiple documente  
- **Confidence Scoring**: Evaluare încredere pentru fiecare răspuns
- **No-Context Handling**: Răspunsuri elegante când nu există informație

### 👥 **Persona Intelligence**
- **Adaptive Language**: Ajustare vocabular pe vârsta și rolul utilizatorului
- **Educational Guidelines**: Respectare principii pedagogice
- **Personalized Examples**: Exemple relevante pentru fiecare persona
- **Progressive Disclosure**: Informații adaptate la nivelul utilizatorului

### ⚡ **Performance Features**
- **Streaming Responses**: Latență redusă cu afișare progresivă
- **Intelligent Caching**: Cache multi-nivel pentru viteza optimă
- **Session Optimization**: Context persistent pentru conversații fluide
- **Load Balancing**: Scalare automată pe bază de trafic

### 🛡️ **Safety & Quality**
- **Content Filtering**: Asigurare conținut educațional adecvat
- **Hallucination Prevention**: Răspunsuri bazate strict pe surse
- **Educational Standards**: Aderență la principiile educaționale
- **Continuous Monitoring**: Monitorizare calitate și siguranță răspunsuri
