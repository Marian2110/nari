# 🎓 Narada Educational Assistant

Intelligent AI-powered educational assistant with advanced RAG (Retrieval-Augmented Generation), multi-persona support, and real-time streaming chat.

[![Python](https://img.shields.io/badge/python-3.11-blue)](backend)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104-green)](backend)
[![Vue](https://img.shields.io/badge/Vue-3-brightgreen)](frontend)

## 🌟 Key Features

### For Students (Elevi)
- 💬 **Interactive Chat** - Natural conversation with AI tutor in Romanian
- 📚 **Document-based Learning** - Ask questions about uploaded educational materials
- 🎯 **Personalized Responses** - Age-appropriate explanations and guidance
- ⚡ **Real-time Streaming** - Fast, responsive answers via Server-Sent Events (SSE)

### For Teachers (Profesori)
- 📖 **Resource Management** - Upload and process educational documents (PDF, DOCX, XLSX, PPTX)
- 🔍 **Semantic Search** - Find relevant content across all uploaded materials
- 🌐 **Multi-language Support** - Automatic translation (Romanian ⟷ English)
- 📊 **Analytics Dashboard** - Track document processing and usage statistics

### For Parents (Părinți)
- 👨‍👩‍👧 **Parental Guidance** - Educational advice and resources
- 📋 **Progress Insights** - Understand educational materials
- 🤝 **School Communication** - Better parent-teacher interaction support

## 🏗️ Architecture

### Advanced RAG System
- **Vector Search** with pgvector for semantic document retrieval
- **Cross-lingual Support** - Query translation and bilingual context
- **Smart Chunking** - Preserves document structure (headings, tables, formulas)
- **Confidence Scoring** - Quality-filtered results with relevance thresholds
- **Citation Tracking** - Source attribution for all answers

### Clean Architecture Backend
- **Dependency Injection** - Modular, testable services
- **Background Processing** - Async document processing with job queues
- **Resilient Design** - Retry strategies, circuit breakers, graceful degradation
- **Caching Layer** - Redis for embeddings and processed documents

## 🛠️ Technology Stack

### Backend
- **FastAPI 0.104** - High-performance async REST API
- **PostgreSQL 15** with **pgvector** - Vector database for embeddings
- **Redis 7.2** - Caching and session management
- **Azure OpenAI GPT-4** - Language model for chat
- **Azure AI Content Safety** - Content moderation
- **Docling** - Advanced document processing library
- **LangChain** - LLM framework and tooling
- **SQLAlchemy 2.0** - Modern ORM with async support

### Frontend
- **Vue 3** + **TypeScript** - Composition API with full type safety
- **Tailwind CSS** - Utility-first styling
- **Pinia** - State management
- **Vite** - Lightning-fast build tool
- **nginx** - Production web server

### Infrastructure
- **Docker Compose** - Local development
- **Azure Container Apps** - Production hosting
- **Azure DevOps Pipelines** - CI/CD automation
- **Azure Key Vault** - Secrets management
- **Azure Blob Storage** - Document storage

## 🚀 Quick Start

### Prerequisites
- Docker and Docker Compose installed
- Git
- For local development: Python 3.11+ and Node.js 18+

### 1. Clone Repository

```bash
git clone <repository-url>
cd narada-monorepo
```

### 2. Configure Environment

Copy and edit the environment file:

```bash
cp backend/.env.template backend/.env
```

Required environment variables:
```bash
# Azure OpenAI
AZURE_OPENAI_API_KEY=your_key
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT_NAME=your_deployment
AZURE_OPENAI_EMBEDDINGS_DEPLOYMENT_NAME=your_embeddings_deployment

# Database
DATABASE_URL=postgresql://narada_user:narada_password@localhost:5433/narada_sessions

# Redis
REDIS_HOST=localhost
REDIS_PORT=6379

# Azure Blob Storage
AZURE_STORAGE_CONNECTION_STRING=your_connection_string
AZURE_STORAGE_CONTAINER_NAME=documents
```

### 3. Start All Services with Docker Compose

```bash
# Start PostgreSQL, Redis, Backend, and Frontend
docker-compose up -d

# Check service status
docker-compose ps

# View logs
docker-compose logs -f backend

# Stop all services
docker-compose down
```

### 4. Initialize Database

```bash
# Create tables and enable pgvector extension
cd backend
python create_tables.py
```

### 5. Access the Application

- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8080
- **API Docs (Swagger)**: http://localhost:8080/docs
- **Admin Dashboard**: http://localhost:8080/api/v1/documents/admin/dashboard
- **PostgreSQL**: localhost:5433 (user: `narada_user`, password: `narada_password`)
- **Redis**: localhost:6379

## 💻 Local Development

### Backend Development

```bash
cd backend

# Setup Python environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Run development server
uvicorn main:app --reload --host 0.0.0.0 --port 8080

# Run tests
pytest tests/ -v

# Run tests with coverage
pytest tests/ --cov=app --cov-report=term-missing
```

**Test Statistics:**
- 198 tests passing
- 72% code coverage
- Unit tests: 168 | Integration tests: 30

For detailed backend documentation, see [Backend README](./backend/README.md).

### Frontend Development

```bash
cd frontend

# Install dependencies
npm install

# Development server
npm run dev

# Build for production
npm run build

# Type checking
npm run type-check

# Linting
npm run lint
```

For frontend guidelines, see [Frontend README](./frontend/README.md).

### Development vs Production Configuration

The project automatically handles different environments:

#### Docker Images
- **Local Development**: Uses `backend/Dockerfile.local` (includes Netskope certificates for corporate environments)
- **Production**: Uses `backend/Dockerfile` (clean image for Azure Container Apps)

> **Note**: Netskope is a corporate security tool that intercepts HTTPS traffic and requires custom certificates. The `nscacert.pem` file is needed for development on company laptops but excluded from production deployments.

#### API Endpoints  
- **Local Development**: Frontend connects directly to `localhost:8080`
- **Production**: Frontend uses nginx proxy routes (`/api/`)

#### Docker Compose
```bash
# Local development (uses Dockerfile.local)
docker-compose up
```

Production deployments automatically use the clean `Dockerfile` without local certificates.

## 📁 Project Structure

```
narada-monorepo/
├── backend/                    # FastAPI backend
│   ├── app/
│   │   ├── api/               # REST API endpoints
│   │   │   └── v2/endpoints/  # Chat and sessions API
│   │   │   └── v1/endpoints/  # Documents API
│   │   ├── application/       # Business logic layer
│   │   │   ├── services/      # Core services (RAG, LLM, chat)
│   │   │   └── interfaces/    # Abstract interfaces
│   │   ├── domain/            # Domain entities
│   │   ├── infrastructure/    # External integrations
│   │   │   ├── database/      # PostgreSQL + pgvector
│   │   │   ├── llm/           # Azure OpenAI
│   │   │   ├── storage/       # Azure Blob Storage
│   │   │   └── moderation/    # Content Safety
│   │   └── core/              # Config, dependencies, logging
│   ├── tests/                 # Test suite (198 tests, 72% coverage)
│   │   ├── unit/             # Unit tests with mocks
│   │   └── integration/      # API integration tests
│   ├── requirements.txt       # Python dependencies
│   └── README.md             # Backend documentation
│
├── frontend/                  # Vue 3 frontend
│   ├── src/
│   │   ├── components/       # Vue components
│   │   ├── views/            # Page views
│   │   ├── services/         # API client services
│   │   ├── stores/           # Pinia state management
│   │   └── types/            # TypeScript types
│   ├── package.json
│   └── README.md            # Frontend documentation
│
├── infrastructure/           # Azure infrastructure scripts
│   ├── scripts/             # Automated provisioning scripts
│   ├── config/              # Environment configuration
│   └── README.md           # Infrastructure guide
│
├── docs/                    # Documentation
│   ├── sistem_chat_*.md    # Chat system documentation
│   └── document_processing_*.md  # Document processing docs
│
├── docker-compose.yml       # Local development stack
├── azure-pipelines.yml      # CI/CD pipeline
├── DEPLOYMENT.md           # Deployment guide
├── INFRASTRUCTURE.md       # Infrastructure setup
└── README.md               # This file
```

## 📚 API Endpoints

### Chat API (v2)
- `POST /api/v2/chat` - Send message and get streaming response
- `GET /api/v2/chat/sessions` - List chat sessions
- `GET /api/v2/chat/sessions/{id}` - Get session messages
- `PUT /api/v2/chat/sessions/{id}/title` - Update session title
- `DELETE /api/v2/chat/sessions/{id}` - Delete session

### Documents API (v1)
- `POST /api/v1/documents/upload` - Upload documents for processing
- `GET /api/v1/documents/list` - List all processed documents
- `GET /api/v1/documents/search` - Search documents by query
- `GET /api/v1/documents/statistics` - Get document statistics
- `DELETE /api/v1/documents/{name}` - Delete document
- `GET /api/v1/documents/admin/dashboard` - Admin dashboard

## 🚢 Production Deployment

For production deployment to Azure:

1. **Setup Self-Hosted Agent** (required for pipelines):
   ```bash
   # See detailed setup guide
   ```
   📖 **[Azure DevOps Agent Setup Guide](docs/AZURE_DEVOPS_AGENT_SETUP.md)**

2. **Setup Infrastructure** (one-time):
   ```bash
   cd infrastructure
   ./setup.sh
   ```
   See [infrastructure/README.md](infrastructure/README.md) for details.

3. **Configure Azure DevOps Pipeline**:
   - Service connection with generated credentials
   - Pipeline runs on push to `main` branch

3. **Deploy**:
   ```bash
   git push origin main
   ```
   Pipeline automatically builds and deploys.

## 🧪 Testing

### Run All Tests
```bash
cd backend
pytest tests/ -v --disable-warnings
```

### Run Specific Test Categories
```bash
# Unit tests only
pytest tests/unit/ -v

# Integration tests only
pytest tests/integration/ -v

# Tests with coverage report
pytest tests/ --cov=app --cov-report=html
```

## 📖 Documentation

- [Backend README](backend/README.md) - Backend setup and architecture
- [Frontend README](frontend/README.md) - Frontend development guide  
- [Infrastructure README](infrastructure/README.md) - Azure provisioning scripts
- [Azure DevOps Agent Setup](docs/AZURE_DEVOPS_AGENT_SETUP.md) - Self-hosted agent guide
- [Chat System Docs](docs/sistem_chat_cheat_sheet.md) - Chat system design
- [Document Processing Docs](docs/document_processing_cheat_sheet.md) - RAG system design

## 🤝 Contributing

When contributing:
1. Follow existing code structure and patterns
2. Write tests for new features (maintain >70% coverage)
3. Use type hints in Python and TypeScript
4. Update documentation for API changes
5. Run tests and linting before committing

## 📝 License

This project is proprietary and confidential.
