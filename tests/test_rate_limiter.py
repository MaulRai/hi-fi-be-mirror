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
    for i in range(5):
        response = client.get("/test")
        assert (
            response.status_code == 200
        ), f"Request ke-{i + 1} dalam batas limit berupa 200 OK"

    response = client.get("/test")
    assert response.status_code == 429, "Request ke-6 ditolak, 429 Too Many Requests"


def test_rate_limit_safe():
    headers = {"X-Forwarded-For": "3.3.3.3"}
    for _ in range(3):
        assert client.get("/test", headers=headers).status_code == 200


def test_independent_ips():
    ip_a = {"X-Forwarded-For": "1.1.1.1"}
    ip_b = {"X-Forwarded-For": "8.8.8.8"}

    for _ in range(5):
        client.get("/test", headers=ip_a)

    assert client.get("/test", headers=ip_a).status_code == 429
    assert client.get("/test", headers=ip_b).status_code == 200
