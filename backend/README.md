# Narada Chatbot Backend

This README contains specific instructions for setting up and developing the backend component of the Narada Chatbot project.

## Overview

The backend implements a FastAPI application with RAG (Retrieval-Augmented Generation) capabilities, using PostgreSQL with pgvector for document storage and retrieval, and integrates with Azure OpenAI for language processing.

## Detailed Setup Instructions

### 1. Install Python with pyenv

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

## Development Guidelines

### Running the Development Server

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8080
```

### Running Tests

```bash
pytest
```

### API Documentation

Once the server is running, access the API documentation at:
- Swagger UI: http://localhost:8080/docs
- ReDoc: http://localhost:8080/redoc

## Backend Architecture

The backend follows a clean architecture approach with the following structure:
- `app/`: Main application code
  - `api/`: API endpoints and routes
  - `application/`: Application services and business logic
  - `domain/`: Domain entities and interfaces
  - `infrastructure/`: Infrastructure implementations (database, LLM, etc.)
- `tests/`: Test suite for the application

For more information about the overall project, refer to the [main README](../README.md) in the project root.
