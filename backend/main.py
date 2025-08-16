import logging
import os

# Fix tokenizers parallelism warning
os.environ["TOKENIZERS_PARALLELISM"] = "false"

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.routers import chat, health, documents

app = FastAPI(
    title="Narada Chatbot API",
    description="API for Narada Chatbot",
    version="0.1.0"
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

# Include routers
app.include_router(chat.router, prefix=settings.API_PREFIX)
app.include_router(health.router, prefix=settings.API_PREFIX)
app.include_router(documents.router, prefix=settings.API_PREFIX)


@app.get("/")
async def root():
    return {"message": "Welcome to Narada Chatbot API"}


if __name__ == "__main__":
    import uvicorn

    # Use UVICORN_RELOAD setting to control reload behavior
    uvicorn.run("main:app", host="0.0.0.0", port=8080, reload=settings.UVICORN_RELOAD)
