"""
Logging configuration for the application
"""
import logging
import sys
from typing import Any, Dict
import json
from datetime import datetime
import logging.config

class JsonFormatter(logging.Formatter):
    """Custom JSON formatter"""
    
    def __init__(self):
        super().__init__()
    
    def format(self, record):
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "message": record.getMessage(),
            "module": record.module,
            "funcName": record.funcName,
            "lineno": record.lineno
        }
        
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
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "json",
                "stream": sys.stderr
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
