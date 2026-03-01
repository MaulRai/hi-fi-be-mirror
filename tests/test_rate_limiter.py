import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.middleware.rate_limiter import RateLimitMiddleware

app = FastAPI()

app.add_middleware(RateLimitMiddleware)

@app.get("/test")
def dummy_endpoint():
    return {"status": "ok"}

client = TestClient(app)

def test_rate_limit_exceeded():
    """
    Skenario: 
    - 5 request pertama diizinkan (200 OK)
    - Request ke-6 ditolak dengan 429 Too Many Requests
    """
    # 1. Lima request pertama berhasil
    for i in range(5):
        response = client.get("/test")
        assert response.status_code == 200, f"Request ke-{i+1} dalam batas limit berupa 200 OK"

    # Request ke-6 ditolak
    response = client.get("/test")
    assert response.status_code == 429, "Request ke-6 ditolak, 429 Too Many Requests"
