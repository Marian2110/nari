import logging
import os
import warnings

from app.core.config import settings
from app.core.logging import setup_logging

# Fix tokenizers parallelism warning
os.environ["TOKENIZERS_PARALLELISM"] = "false"

# Setup structured logging
setup_logging(debug=settings.DEBUG)

# Suppress Pydantic warnings about protected namespaces
warnings.filterwarnings(
    "ignore",
    message=r"Field \"model_.*\" has conflict with protected namespace \"model_\"\.",
    category=UserWarning
)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.v1.endpoints import chat, health, documents
from app.api.v2.endpoints import chat_v2

app = FastAPI(
    title="Narada Chatbot API",
    description="API for Narada Chatbot ",
    version="1.0.0"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

# Reduce noisy third-party loggers in production (keep detail when DEBUG=True)
if not settings.DEBUG:
    for noisy in [
        "docling",
        "easyocr",
        "azure.core.pipeline.policies.http_logging_policy",
        "httpx",
    ]:
        logging.getLogger(noisy).setLevel(logging.WARNING)

# Include routers with versioned API
app.include_router(chat.router, prefix=settings.API_PREFIX)
app.include_router(chat_v2.router, prefix="/api/v2")
app.include_router(health.router, prefix=settings.API_PREFIX)
app.include_router(documents.router, prefix=settings.API_PREFIX)


# Shutdown event handler to properly stop background tasks
@app.on_event("shutdown")
async def shutdown_event():
    """Handle application shutdown - stop background tasks gracefully"""
    import logging
    from app.api.v1.endpoints.documents import _stop_auto_cleanup_task

    logging.info("Application shutdown initiated - stopping background tasks...")
    _stop_auto_cleanup_task()
    logging.info("Background tasks stopped successfully")


@app.get("/")
async def root():
    return {"message": "Welcome to Narada Chatbot API "}


@app.get("/health")
async def health_check():
    return {"status": "healthy", "version": "1.0.0"}


if __name__ == "__main__":
    import uvicorn

    # Use UVICORN_RELOAD setting to control reload behavior
    uvicorn.run("main:app", host="0.0.0.0", port=8080, reload=settings.UVICORN_RELOAD)
