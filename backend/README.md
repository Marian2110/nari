# Narada Backend API

FastAPI-based backend with advanced RAG capabilities, clean architecture, and comprehensive test coverage.

## 📊 Quick Stats

- **Python**: 3.11.2
- **Framework**: FastAPI 0.104
- **Database**: PostgreSQL 15 + pgvector
- **Cache**: Redis 7.2

## 🏗️ Architecture Overview

The backend follows **Clean Architecture** principles with strict dependency injection:

```
app/
├── api/                    # REST API layer (controllers)
│   ├── /endpoints/      # Chat, Sessions, Documents endpoints
├── application/           # Business logic layer
│   ├── services/         # Core services (orchestration)
│   │   ├── chat_orchestrator.py
│   │   ├── rag_service.py
│   │   ├── document_processing_service.py
│   │   └── llm/         # LLM adapters
│   └── interfaces/       # Abstract interfaces (contracts)
├── domain/               # Domain entities and rules
│   ├── entities/        # Data models
│   └── exceptions/      # Custom exceptions
├── infrastructure/       # External integrations
│   ├── database/        # PostgreSQL + pgvector
│   ├── llm/            # Azure OpenAI
│   ├── storage/        # Azure Blob Storage
│   ├── cache/          # Redis
│   ├── moderation/     # Azure Content Safety
│   └── translation/    # Azure Translator
└── core/               # Config, dependencies, logging
```

### Key Design Patterns

- **Dependency Injection**: Services receive dependencies via constructor
- **Repository Pattern**: Database access abstracted behind interfaces
- **Strategy Pattern**: Retry strategies, caching strategies
- **Factory Pattern**: Job processing, LLM service creation
- **Adapter Pattern**: OpenAI service adapters

## 🛠️ Setup Instructions

### Prerequisites

- Python 3.11.2 or higher
- PostgreSQL 15 with pgvector extension
- Redis 7.2
- Azure OpenAI account with GPT-4 access

### 1. Install Python with pyenv (Recommended)

#### 1.1 Install pyenv

For macOS:

```bash
brew install pyenv
```

For Ubuntu:

```bash
curl https://pyenv.run | bash
```

Add pyenv to your shell configuration file (`~/.bashrc` or `~/.zshrc`):

```bash
# pyenv configuration
export PATH="$HOME/.pyenv/bin:$PATH"
eval "$(pyenv init --path)"
eval "$(pyenv virtualenv-init -)"
```

Reload the shell:

```bash
source ~/.bashrc  # or source ~/.zshrc
```

#### 1.2 Install a Specific Python Version

List available Python versions:

```bash
pyenv install --list
```

Install your desired version (e.g., 3.11.2):

```bash
pyenv install 3.11.2
```

Set the Python version for the project:

```bash
pyenv local 3.11.2
```

Verify the Python version:

```bash
python --version
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

### 3. Activate the Virtual Environment

#### For macOS/Linux:

```bash
source .venv/bin/activate
```

#### For Windows:

```bash
.venv\Scripts\activate
```

### 4. Install Dependencies

Update pip to the latest version:

```bash
pip install --upgrade pip
```

Install required packages:

```bash
pip install -r requirements.txt
```

### 5. Configuration

Create a `.env` file in the root of the project by copying the `.env.template` file:

```bash
cp .env.template .env
```

Edit the `.env` file with appropriate values for your environment.

## 💻 Development

### Running the Development Server

```bash
# Activate virtual environment
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Run with auto-reload
uvicorn main:app --reload --host 0.0.0.0 --port 8080
```

### API Documentation

- **Swagger UI**: http://localhost:8080/docs
- **ReDoc**: http://localhost:8080/redoc
- **OpenAPI JSON**: http://localhost:8080/openapi.json

### Docker Configuration

The backend uses different Docker images for development and production:

#### Files
- **`Dockerfile`**: Clean production image (used by Azure Container Apps)
- **`Dockerfile.local`**: Development image with Netskope certificates (used by docker-compose)

#### Netskope Certificate Requirement

**What is Netskope?**
Netskope is a corporate security tool (SASE/Zero Trust platform) installed on company laptops that intercepts all HTTPS traffic for security scanning. This requires custom SSL certificates to be added to applications.

**Why do we need it?**
Without the Netskope certificate (`nscacert.pem`), API calls to external services (Azure OpenAI, HuggingFace, etc.) will fail with SSL verification errors in corporate environments.

**Certificate Location:**
The certificate should be placed at `backend/nscacert.pem` and is automatically added to the system CA bundle during Docker build.


#### Usage
```bash
# Local development (uses Dockerfile.local with Netskope certificate)
docker-compose up

# Production deployment uses clean Dockerfile automatically (no certificates)
```

This ensures corporate certificates never reach production deployments while maintaining functionality in development.

## 🧪 Testing

### Test Infrastructure

Tests use **testcontainers-python** for complete isolation:

- **Automatic PostgreSQL container** with pgvector extension
- **No manual database setup required** - container starts automatically
- **Clean state for every test** - tables created/dropped per test function
- **Zero configuration** - works out of the box

### Run All Tests

```bash
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=app --cov-report=term-missing --cov-report=html

# Generate XML report
pytest tests/ --cov=app --cov-report=xml:coverage.xml
```

### Run Specific Tests

```bash
# Unit tests only
pytest tests/unit/ -v

# Integration tests only
pytest tests/integration/ -v

# Specific test file
pytest tests/unit/test_chat_orchestrator.py -v

# Specific test
pytest tests/unit/test_chat_orchestrator.py::test_process_chat_message -v
```

### Test Conventions

- Use `unittest.mock` and `pytest` for mocking
- Use `AsyncMock` for async functions
- Use `pytest.mark.asyncio` for async tests
- Integration tests use FastAPI `TestClient` with dependency overrides
- Mock external services (Azure OpenAI, Blob Storage, etc.)
- **Testcontainers** provide isolated PostgreSQL with pgvector for integration tests

### Available Test Fixtures (conftest.py)

```python
# Session-scoped - shared across all tests
postgres_container       # PostgreSQL container with pgvector
test_database_url        # Connection URL for test database

# Function-scoped - fresh for each test
db_engine               # SQLAlchemy engine with clean tables
db_session              # Database session with automatic rollback
clean_database          # Explicitly truncate all tables
```

### How It Works

1. **First test run**: Docker pulls `pgvector/pgvector:pg16` image (~1-2 min)
2. **Container startup**: PostgreSQL starts in ~2-3 seconds
3. **Per test**: Tables created → test runs → tables dropped
4. **After all tests**: Container automatically stopped and removed

### Coverage Goals

- **Maintain >70% overall coverage**
- New features should have >80% coverage
- Critical paths (chat, RAG, document processing) should have >85% coverage

## 📡 API Endpoints

### Chat API (v2)

#### `POST /api/v2/chat`

Stream chat responses with SSE.

**Request:**

```json
{
  "messages": [
    {"role": "user", "content": "Care este capitala Romaniei?"}
  ],
  "persona": "elev"  // "elev", "profesor", "parinte"
}
```

**Response:** Server-Sent Events stream

```
data: {"status": "processing"}
data: {"text": "Buc"}
data: {"text": "ureș"}
data: {"text": "ti!"}
data: {"status": "done"}
```

#### `GET /api/v2/chat/sessions`

List all chat sessions.

#### `GET /api/v2/chat/sessions/{session_id}`

Get messages for a session.

#### `PUT /api/v2/chat/sessions/{session_id}/title`

Update session title.

#### `DELETE /api/v2/chat/sessions/{session_id}`

Delete a session.

### Documents API (v1)

#### `POST /api/v1/documents/upload`

Upload documents for processing.

**Request:** `multipart/form-data`

- `files`: List of files (PDF, DOCX, XLSX, PPTX, MD, HTML)
- `translate`: Boolean (optional, default: false)

**Response:**

```json
{
  "message": "Upload job started successfully for 1 file(s)",
  "job_id": "uuid",
  "status": "processing",
  "total_files": 1,
  "tracking_url": "/documents/upload/status/{job_id}"
}
```

#### `GET /api/v1/documents/list`

List all processed documents with metadata.

#### `GET /api/v1/documents/search`

Search documents by query.

**Query params:**

- `query`: Search query
- `k`: Number of results (default: 5)

#### `GET /api/v1/documents/statistics`

Get document statistics.

#### `DELETE /api/v1/documents/{document_name}`

Delete a document and its chunks.

## 📚 Core Services

### ChatOrchestrator

Orchestrates chat flow with moderation, RAG, and LLM.

**Responsibilities:**

- Input moderation
- Context retrieval from RAG
- Persona-based prompt selection
- LLM streaming
- Chat history persistence

### RAGService

Retrieval-Augmented Generation with cross-lingual support.

**Features:**

- Vector similarity search
- Cross-lingual query translation (RO ⟷ EN)
- Educational query enhancement
- Confidence scoring and filtering
- Source attribution

### DocumentProcessingService

Processes and chunks documents using Docling.

**Capabilities:**

- Advanced PDF/DOCX/XLSX/PPTX parsing
- Table and formula extraction
- Hierarchical chunking
- Metadata enrichment
- Embedding generation

### ResilientDocumentService

Background document processing with retry logic.

**Features:**

- Job queue management
- Exponential backoff retry
- Dead letter queue for failures
- Caching (Redis)
- Processing statistics

## 🔧 Utilities

### Logging

Structured JSON logging:

```python
import logging
logger = logging.getLogger(__name__)

logger.info("Processing document", extra={"doc_name": "test.pdf"})
logger.error("Failed to process", exc_info=True)
```

### Configuration

Settings managed via Pydantic:

```python
from app.core.config import settings

api_key = settings.AZURE_OPENAI_API_KEY
db_url = settings.DATABASE_URL
```

### Database Migrations

```bash
# Create tables
python create_tables.py

# Access PostgreSQL
docker exec -it narada-monorepo-postgres-1 psql -U narada_user -d narada_sessions
```

## 🐛 Troubleshooting

### Common Issues

**Import Errors**

```bash
# Ensure virtual environment is activated
source .venv/bin/activate

# Reinstall dependencies
pip install -r requirements.txt
```

**Database Connection Issues**

```bash
# Check PostgreSQL is running
docker-compose ps postgres

# Test connection
psql "postgresql://narada_user:narada_password@localhost:5433/narada_sessions"
```

**Redis Connection Issues**

```bash
# Check Redis is running
docker-compose ps redis

# Test connection
redis-cli -p 6379 ping
```

**Tests Failing**

```bash
# Run with verbose output
pytest tests/ -v -s
```

## 📝 Additional Resources

- [Main README](../README.md) - Overall project documentation
- [Chat System Docs](../docs/sistem_chat_cheat_sheet.md) - Chat architecture
- [Document Processing Docs](../docs/document_processing_cheat_sheet.md) - RAG system
- [DEPLOYMENT.md](../DEPLOYMENT.md) - Deployment guide
- [INFRASTRUCTURE.md](../INFRASTRUCTURE.md) - Infrastructure setup
