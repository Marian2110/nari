"""
Configuration settings for the application
"""
import os

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict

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

    # Primary Language settings for translation
    PRIMARY_LANGUAGE: str = os.getenv("PRIMARY_LANGUAGE", "en")

    # Document Translation settings (minimal essential configuration)
    DOCUMENT_TRANSLATION_ENABLED: bool = os.getenv("DOCUMENT_TRANSLATION_ENABLED", "true").lower() == "true"
    DOCUMENT_TRANSLATION_TIMEOUT: int = int(os.getenv("DOCUMENT_TRANSLATION_TIMEOUT", "1800"))  # 30 minutes

    # Query Rewriter settings - simple retry mechanism when no context found
    QUERY_REWRITE_ENABLED: bool = os.getenv("QUERY_REWRITE_ENABLED", "true").lower() == "true"
    QUERY_REWRITE_MAX_HISTORY_TURNS: int = int(os.getenv("QUERY_REWRITE_MAX_HISTORY_TURNS", "3"))
    QUERY_REWRITE_TEMPERATURE: float = float(os.getenv("QUERY_REWRITE_TEMPERATURE", "0.2"))

    # Azure OpenAI settings
    AZURE_OPENAI_API_KEY: str = os.getenv("AZURE_OPENAI_API_KEY", "")
    AZURE_OPENAI_ENDPOINT: str = os.getenv("AZURE_OPENAI_ENDPOINT", "")
    AZURE_OPENAI_API_VERSION: str = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview")
    AZURE_OPENAI_DEPLOYMENT_NAME: str = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "")

    # Azure AI Content Safety settings (conform quickstart oficial)
    CONTENT_SAFETY_ENDPOINT: str = os.getenv("CONTENT_SAFETY_ENDPOINT", "")
    CONTENT_SAFETY_KEY: str = os.getenv("CONTENT_SAFETY_KEY", "")
    CONTENT_SAFETY_TIMEOUT: float = float(os.getenv("CONTENT_SAFETY_TIMEOUT", "5.0"))
    CONTENT_SAFETY_CACHE_TTL: int = int(os.getenv("CONTENT_SAFETY_CACHE_TTL", "3600"))

    # Azure Translator settings
    AZURE_TRANSLATOR_KEY: str = os.getenv("AZURE_TRANSLATOR_KEY", "")
    AZURE_TRANSLATOR_ENDPOINT: str = os.getenv("AZURE_TRANSLATOR_ENDPOINT", "")
    AZURE_TRANSLATOR_REGION: str = os.getenv("AZURE_TRANSLATOR_REGION", "westeurope")

    # Azure OpenAI Embeddings - uses same endpoint/key as main OpenAI
    AZURE_OPENAI_EMBEDDINGS_DEPLOYMENT_NAME: str = os.getenv("AZURE_OPENAI_EMBEDDINGS_DEPLOYMENT_NAME", "")

    # Azure Blob Storage settings
    AZURE_STORAGE_CONNECTION_STRING: str = os.getenv("AZURE_STORAGE_CONNECTION_STRING", "")
    AZURE_STORAGE_CONTAINER_NAME: str = os.getenv("AZURE_STORAGE_CONTAINER_NAME", "documents")

    # PostgreSQL settings
    DATABASE_URL: str = os.getenv("DATABASE_URL")

    # Redis Cache settings (local development + Azure Cache for Redis)
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_USERNAME: str = os.getenv("REDIS_USERNAME", "")  # For Azure Cache for Redis
    REDIS_PASSWORD: str = os.getenv("REDIS_PASSWORD", "")
    REDIS_SSL: bool = os.getenv("REDIS_SSL", "false").lower() == "true"
    REDIS_DB: int = int(os.getenv("REDIS_DB", "0"))
    CACHE_TTL_SECONDS: int = int(os.getenv("CACHE_TTL_SECONDS", str(7 * 24 * 3600)))  # 7 days default

    # Job processing settings
    JOBS_DATA_DIR: str = "/tmp/narada_jobs"

    model_config = ConfigDict()


settings = Settings()
