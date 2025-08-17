from fastapi import APIRouter
from typing import Dict, Any
from sqlalchemy import text

from app.infrastructure.cache.redis_cache_service import get_redis_cache
from app.domain.entities.database import engine

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check():
    """
    Basic health check - API status only
    """
    return {"status": "healthy"}


@router.get("/health/detailed")
async def detailed_health_check() -> Dict[str, Any]:
    """
    Detailed health check including Redis and database connectivity
    """
    health_status = {
        "api": "healthy",
        "timestamp": None,
        "services": {}
    }
    
    import datetime
    health_status["timestamp"] = datetime.datetime.utcnow().isoformat()
    
    # Check Redis connection
    try:
        redis_cache = get_redis_cache()
        redis_stats = redis_cache.get_cache_stats()
        health_status["services"]["redis"] = {
            "status": "connected" if redis_stats.get("connected") else "disconnected",
            "details": redis_stats
        }
    except Exception as e:
        health_status["services"]["redis"] = {
            "status": "error",
            "error": str(e)
        }
    
    # Check database connection
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1 as test"))
            result.fetchone()
        health_status["services"]["database"] = {
            "status": "connected",
            "type": "postgresql"
        }
    except Exception as e:
        health_status["services"]["database"] = {
            "status": "error",
            "error": str(e)
        }
    
    # Overall status
    all_services_healthy = all(
        service.get("status") == "connected" 
        for service in health_status["services"].values()
    )
    
    if not all_services_healthy:
        health_status["api"] = "degraded"
    
    return health_status

