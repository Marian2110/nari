import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI

from app.routers.health import router as health_router

app = FastAPI()
app.include_router(health_router, prefix="/api/v1")
client = TestClient(app)

def test_health_endpoint():
    response = client.get("/api/v1/health")

    assert response.status_code == 200

    assert response.json() == {"status": "healthy"}
