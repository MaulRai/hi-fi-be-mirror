import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

# Import middleware yang (mungkin) belum dibuat untuk melihatnya FAILED (Fase RED)
from app.middleware.rate_limiter import RateLimitMiddleware

# Setup dummy FastAPI app
app = FastAPI()

# Tambahkan middleware ke app dummy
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
    # 1. Lakukan 5 request pertama (harus berhasil)
    for i in range(5):
        response = client.get("/test")
        assert response.status_code == 200, f"Request ke-{i+1} dalam batas limit harus 200 OK"

    # 2. Lakukan request ke-6 (harus ditolak)
    response = client.get("/test")
    assert response.status_code == 429, "Request ke-6 harus ditolak dengan 429 Too Many Requests"
