"""
Configuration settings for the application
"""
import os
from pydantic import BaseModel
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class Settings(BaseModel):
    """Application settings"""
    APP_NAME: str = os.getenv("APP_NAME", "Narada Chatbot")
    DEBUG: bool = os.getenv("DEBUG", "False").lower() == "true"
    API_PREFIX: str = "/api/v1"

    # Azure OpenAI settings
    AZURE_OPENAI_API_KEY: str = os.getenv("AZURE_OPENAI_API_KEY", "")
    AZURE_OPENAI_ENDPOINT: str = os.getenv("AZURE_OPENAI_ENDPOINT", "")
    AZURE_OPENAI_API_VERSION: str = os.getenv("AZURE_OPENAI_API_VERSION", "2023-05-15")
    AZURE_OPENAI_DEPLOYMENT_NAME: str = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "")

    # Azure OpenAI Embeddings specific settings
    AZURE_OPENAI_EMBEDDINGS_API_KEY: str = os.getenv("AZURE_OPENAI_EMBEDDINGS_API_KEY", "")
    AZURE_OPENAI_EMBEDDINGS_ENDPOINT: str = os.getenv("AZURE_OPENAI_EMBEDDINGS_ENDPOINT", "")
    AZURE_OPENAI_EMBEDDINGS_API_VERSION: str = "2023-05-15"
    AZURE_OPENAI_EMBEDDINGS_MODEL_NAME: str = os.getenv("AZURE_OPENAI_EMBEDDINGS_MODEL_NAME", "text-embedding-3-small")
    AZURE_OPENAI_EMBEDDINGS_DEPLOYMENT_NAME: str = os.getenv("AZURE_OPENAI_EMBEDDINGS_DEPLOYMENT_NAME", "")

    # Azure Blob Storage settings
    AZURE_STORAGE_CONNECTION_STRING: str = os.getenv("AZURE_STORAGE_CONNECTION_STRING", "")
    AZURE_STORAGE_CONTAINER_NAME: str = os.getenv("AZURE_STORAGE_CONTAINER_NAME", "documents")

    # ChromaDB settings - always use Docker container
    CHROMA_DB_HOST: str = os.getenv("CHROMA_DB_HOST", "chroma")
    CHROMA_DB_PORT: int = int(os.getenv("CHROMA_DB_PORT", "8000"))
    
    # PostgreSQL settings
    DATABASE_URL: str = os.getenv("DATABASE_URL")

    class Config:
        env_file = ".env"


settings = Settings()
