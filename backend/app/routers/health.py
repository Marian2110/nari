from fastapi import APIRouter
from typing import Dict, Any
from sqlalchemy import text

from app.services.redis_cache_service import get_redis_cache
from app.models.database import engine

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


@router.get("/health/redis")
async def redis_health_check() -> Dict[str, Any]:
    """
    Redis-specific health check and basic functionality test
    """
    try:
        redis_cache = get_redis_cache()
        
        # Get basic stats
        stats = redis_cache.get_cache_stats()
        
        # Test basic operations if connected
        test_results = {}
        if stats.get("connected"):
            # Test set/get operation
            test_key = "health_check_test"
            test_value = "test_value_12345"
            
            try:
                # Test caching a simple value
                success = redis_cache.cache_job_metadata(test_key, {"test": test_value}, ttl=60)
                if success:
                    # Test retrieving it
                    retrieved = redis_cache.get_job_metadata(test_key)
                    if retrieved and retrieved.get("test") == test_value:
                        test_results["read_write"] = "success"
                    else:
                        test_results["read_write"] = "failed_retrieval"
                else:
                    test_results["read_write"] = "failed_write"
            except Exception as e:
                test_results["read_write"] = f"error: {str(e)}"
        
        return {
            "status": "connected" if stats.get("connected") else "disconnected",
            "stats": stats,
            "test_results": test_results
        }
        
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }
