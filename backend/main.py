import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import asyncio
from app.core.config import settings
from app.routers import chat, health, documents
from app.services.blob_sync_service import BlobSyncService
from app.services.document_service import DocumentProcessingService
from app.models.database import create_tables

app = FastAPI(
    title="Narada Chatbot API",
    description="API for Narada Chatbot",
    version="0.1.0"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Adjust this in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

# Include routers
app.include_router(chat.router, prefix=settings.API_PREFIX)
app.include_router(health.router, prefix=settings.API_PREFIX)
app.include_router(documents.router, prefix=settings.API_PREFIX)

# Initialize services for background tasks
document_service = DocumentProcessingService()
blob_sync_service = BlobSyncService(document_service=document_service)


@app.on_event("startup")
async def startup_event():
    """Run tasks on application startup"""
    # Initialize database tables
    create_tables()
    logging.info("Database tables initialized")
    
    # Run blob synchronization in a background task to not block startup
    asyncio.create_task(sync_blobs_background())

async def sync_blobs_background():
    """Run blob synchronization in background"""
    try:
        logging.info("Starting blob synchronization...")
        # Run synchronization in a separate thread to not block the event loop
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, blob_sync_service.sync_blobs)
        logging.info(f"Blob synchronization completed: {result}")
    except Exception as e:
        logging.error(f"Error during blob synchronization: {e}")

@app.get("/")
async def root():
    return {"message": "Welcome to Narada Chatbot API"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8080, reload=True)
