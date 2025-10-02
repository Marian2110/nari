"""
Logging configuration for the application
"""
import logging
import sys
from typing import Any, Dict
import json
from datetime import datetime, timezone
import logging.config
from contextvars import ContextVar

# Context variables for request / session correlation
request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
session_id_var: ContextVar[str | None] = ContextVar("session_id", default=None)


class CorrelationFilter(logging.Filter):
    """Logging filter that injects correlation / session IDs into each record if present in contextvars."""

    def filter(self, record: logging.LogRecord) -> bool:  # type: ignore[override]
        try:
            rid = request_id_var.get()
            sid = session_id_var.get()
        except Exception:
            rid = None
            sid = None
        if rid is not None:
            record.request_id = rid  # type: ignore[attr-defined]
        if sid is not None:
            record.session_id = sid  # type: ignore[attr-defined]
        return True


def set_request_context(request_id: str | None = None, session_id: str | None = None):
    """Helper to set request/session IDs in context. Returns tokens so caller may reset.

    Args:
        request_id: Correlation / request identifier (UUID recommended)
        session_id: Chat session identifier if available
    Returns:
        tuple of context tokens (request_token, session_token)
    """
    rid_token = request_id_var.set(request_id)  # type: ignore[arg-type]
    sid_token = session_id_var.set(session_id)  # type: ignore[arg-type]
    return rid_token, sid_token


def reset_request_context(rid_token, sid_token):
    """Reset context vars using tokens obtained from set_request_context."""
    try:
        request_id_var.reset(rid_token)
        session_id_var.reset(sid_token)
    except Exception:
        # Non-fatal; avoid breaking request teardown due to logging context cleanup
        pass

class JsonFormatter(logging.Formatter):
    """Custom JSON formatter"""
    
    def __init__(self):
        super().__init__()
    
    def format(self, record):
        log_data: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "message": record.getMessage(),
            "module": record.module,
            "funcName": record.funcName,
            "lineno": record.lineno
        }

        # Attach correlation identifiers if present
        for attr in ("request_id", "session_id"):
            if hasattr(record, attr):
                value = getattr(record, attr)
                if value is not None:
                    log_data[attr] = value
        
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
            
        if hasattr(record, "extra"):
            log_data.update(record.extra)
            
        return json.dumps(log_data)

def setup_logging(debug: bool = False) -> None:
    """
    Configure structured JSON logging for the application
    
    Args:
        debug: Enable debug logging if True
    """
    log_config = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "json": {
                "()": "app.core.logging.JsonFormatter",
            }
        },
        "filters": {
            "correlation": {
                "()": "app.core.logging.CorrelationFilter"
            }
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "json",
                "stream": sys.stderr,
                "filters": ["correlation"],
            }
        },
        "loggers": {
            "": {
                "handlers": ["console"],
                "level": "DEBUG" if debug else "INFO",
                "propagate": True
            },
            "app": {
                "handlers": ["console"],
                "level": "DEBUG" if debug else "INFO",
                "propagate": False
            }
        }
    }
    
    logging.config.dictConfig(log_config)

