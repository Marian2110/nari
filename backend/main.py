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

from fastapi import FastAPI, Request
from starlette.middleware.base import BaseHTTPMiddleware
import uuid
from app.core.logging import set_request_context, reset_request_context
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.core.config import settings
from app.api.endpoints import chat, health, documents, feedback


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: nothing required now
    yield
    # Shutdown: stop background tasks gracefully
    import logging
    from app.api.endpoints.managers.cleanup_manager import stop_auto_cleanup_task
    logging.info("Application shutdown initiated - stopping background tasks...")
    stop_auto_cleanup_task()
    logging.info("Background tasks stopped successfully")


app = FastAPI(
    title="Narada Chatbot API",
    description="API for Narada Chatbot ",
    version="1.0.0",
    lifespan=lifespan,
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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


# Correlation / Session ID Middleware
class CorrelationMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Generate a request id (or reuse incoming header if present)
        incoming_req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())

        # Session may be passed via header (chat endpoints use 'session_id')
        incoming_session_id = request.headers.get("session_id") or request.headers.get("X-Session-ID")

        rid_token, sid_token = set_request_context(incoming_req_id, incoming_session_id)
        try:
            response = await call_next(request)
            # Propagate ids back in response headers
            response.headers.setdefault("X-Request-ID", incoming_req_id)
            if incoming_session_id:
                response.headers.setdefault("X-Session-ID", incoming_session_id)
            return response
        finally:
            reset_request_context(rid_token, sid_token)


app.add_middleware(CorrelationMiddleware)

# API router inclusion.
# Note: The chat router uses the '/api/v2' prefix (set in its router definition) to maintain compatibility with the production frontend.
# Other routers use '/api' or their own prefixes as defined in their respective router files.
app.include_router(chat.router)
app.include_router(health.router)
app.include_router(documents.router)
app.include_router(feedback.router)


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
