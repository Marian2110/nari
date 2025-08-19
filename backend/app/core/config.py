"""
Configuration settings for the application
"""
import os

from dotenv import load_dotenv
from pydantic import BaseModel

# Load environment variables from .env file
load_dotenv()


class Settings(BaseModel):
    """Application settings"""
    APP_NAME: str = os.getenv("APP_NAME", "Narada Chatbot")
    DEBUG: bool = os.getenv("DEBUG", "False").lower() == "true"
    API_PREFIX: str = "/api/v1"
    UVICORN_RELOAD: bool = os.getenv("UVICORN_RELOAD", "false").lower() == "true"
    
    # Database connection pooling settings
    SQLALCHEMY_ENGINE_OPTIONS: dict = {
        'pool_size': int(os.getenv("DB_POOL_SIZE", "10")),
        'max_overflow': int(os.getenv("DB_MAX_OVERFLOW", "20")),
        'pool_timeout': int(os.getenv("DB_POOL_TIMEOUT", "30")),
        'pool_recycle': int(os.getenv("DB_POOL_RECYCLE", "1800")),
        'pool_pre_ping': True,
    }

    # Query Rewriter settings - simple retry mechanism when no context found
    QUERY_REWRITE_ENABLED: bool = os.getenv("QUERY_REWRITE_ENABLED", "true").lower() == "true"
    QUERY_REWRITE_MAX_HISTORY_TURNS: int = int(os.getenv("QUERY_REWRITE_MAX_HISTORY_TURNS", "3"))
    QUERY_REWRITE_TEMPERATURE: float = float(os.getenv("QUERY_REWRITE_TEMPERATURE", "0.2"))

    # Azure OpenAI settings
    AZURE_OPENAI_API_KEY: str = os.getenv("AZURE_OPENAI_API_KEY", "")
    AZURE_OPENAI_ENDPOINT: str = os.getenv("AZURE_OPENAI_ENDPOINT", "")
    AZURE_OPENAI_API_VERSION: str = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview")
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

    # PostgreSQL settings
    DATABASE_URL: str = os.getenv("DATABASE_URL")
    DATABASE_URL_ASYNC: str = os.getenv("DATABASE_URL_ASYNC", DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://") if DATABASE_URL else "")
    
    # Redis Cache settings (local development + Azure Cache for Redis)
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_USERNAME: str = os.getenv("REDIS_USERNAME", "")  # For Azure Cache for Redis
    REDIS_PASSWORD: str = os.getenv("REDIS_PASSWORD", "")
    REDIS_SSL: bool = os.getenv("REDIS_SSL", "false").lower() == "true"
    REDIS_DB: int = int(os.getenv("REDIS_DB", "0"))
    CACHE_TTL_SECONDS: int = int(os.getenv("CACHE_TTL_SECONDS", str(7 * 24 * 3600)))  # 7 days default


    class Config:
        env_file = ".env"


settings = Settings()
