# 🎓 Narada Chatbot

Intelligent educational assistant with support for RAG (Retrieval-Augmented Generation) and interactive chat.

## About the Project

Narada is an AI-powered educational assistant that offers:

- **Personalized interactive chat** for students, teachers, and parents
- **Intelligent information retrieval** (RAG) from educational documents and resources
- **User-friendly interface** for natural interaction with educational content
- **Adaptation to various educational contexts** through personalization and continuous learning

The project implements modern RAG (Retrieval-Augmented Generation) architecture that combines vector search with text
generation, providing precise and relevant answers based on educational resources.

## Technology Stack

### Backend

- **FastAPI** - Modern REST API
- **PostgreSQL** - Main database
- **pgvector** - Vector database for RAG
- **LangChain** - Framework for LLM
- **Azure OpenAI** - Language model

### Frontend

- **Vue 3** + **TypeScript** - Reactive framework
- **Tailwind CSS** - Styling
- **Vite** - Fast build tool
- **nginx** - Web server for production

## 🛠️ Installation and Setup

### 1. Clone and Setup

```bash
git clone https://dev.azure.com/genAI-T2/_git/narada-chatbot
cd narada-chatbot
```

### 2. Configure Environment Variables

Copy and configure the `.env` file in the `backend/` directory:

```bash
cp backend/.env.template backend/.env
# Edit backend/.env with your vars values
```

## 🚀 Deployment

Narada can be deployed in multiple ways:

1. **Local Development** using Docker Compose
2. **Production** using Azure DevOps Pipeline

For detailed deployment instructions, please refer to the [Deployment Guide](DEPLOYMENT.md).

### 3. Complete Setup

```bash
# Start all services
docker-compose up -d

# Check status
docker-compose ps

# View logs
docker-compose logs -f
```

### 4. Access the Application

- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8080
- **API Docs**: http://localhost:8080/docs

## Development

### Backend Development

```bash
cd backend
python -m venv venv
source venv/bin/activate  # or `venv\Scripts\activate` on Windows
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8080
```

For detailed backend setup instructions, including Python environment configuration and advanced setup options, see the [Backend README](./backend/README.md).

### Frontend Development

```bash
cd frontend
npm install
npm run dev
```

For detailed frontend development guidelines, IDE configuration, and TypeScript support, see the [Frontend README](./frontend/README.md).

## Project Structure

This is a monorepo project with the following structure:
- **Root**: Overall project configuration and documentation
- **Backend**: FastAPI-based backend with RAG capabilities and document processing
- **Frontend**: Vue 3 application with modern UI for educational interaction

Each component has its own dedicated README with specific instructions for that part of the project.
