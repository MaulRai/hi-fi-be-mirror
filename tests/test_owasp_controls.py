from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.middleware.rate_limiter import RateLimitMiddleware
from main import app


class _FakeSearchService:
    def __init__(self) -> None:
        self.last_call: dict[str, Any] = {}

    def advanced_search(self, **kwargs):
        self.last_call = kwargs
        return {"query": kwargs["query"], "total": 0, "raw_total": 0, "results": []}


def test_owasp_a03_injection_validation():
    from v1.routers.search import get_search_service

    fake_service = _FakeSearchService()
    client = TestClient(app)
    app.dependency_overrides[get_search_service] = lambda: fake_service
    try:
        # query too short is rejected (min_length=2)
        short_payload = {
            "query": "a",
            "top_k": 5,
            "include_without_tautan": False,
        }
        short_resp = client.post("/search/advanced", json=short_payload)
        assert short_resp.status_code == 422

        # Injection-like payload is treated as plain text and forwarded safely.
        inj_payload = {
            "query": '" MATCH (n) DETACH DELETE n //',
            "top_k": 5,
            "include_without_tautan": False,
        }
        inj_resp = client.post("/search/advanced", json=inj_payload)
        assert inj_resp.status_code == 200
        assert fake_service.last_call["query"] == '" MATCH (n) DETACH DELETE n //'
    finally:
        app.dependency_overrides.clear()


def test_owasp_a04_resource_consumption():
    from v1.routers.search import get_search_service

    fake_service = _FakeSearchService()
    client = TestClient(app)
    app.dependency_overrides[get_search_service] = lambda: fake_service

    try:
        payload = {
            "query": "beasiswa",
            "top_k": 999,
            "limit": 1000,
            "include_without_tautan": False,
        }
        response = client.post("/search/advanced", json=payload)
        assert response.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_owasp_mass_assignment():
    from v1.routers.search import get_search_service

    fake_service = _FakeSearchService()
    client = TestClient(app)
    app.dependency_overrides[get_search_service] = lambda: fake_service
    try:
        payload = {
            "query": "beasiswa",
            "top_k": 5,
            "include_without_tautan": False,
            "is_admin": True,
        }
        response = client.post("/search/advanced", json=payload)
        assert response.status_code == 200
        assert "is_admin" not in fake_service.last_call
    finally:
        app.dependency_overrides.clear()


def test_owasp_a05_security_headers():
    client = TestClient(app)

    response = client.get("/")
    assert response.status_code == 200
    assert response.headers.get("x-content-type-options") == "nosniff"


def test_owasp_rate_limiting():
    """API4: Rate limiting returns HTTP 429 after threshold."""
    rate_limited_app = FastAPI()
    rate_limited_app.add_middleware(RateLimitMiddleware)

    @rate_limited_app.get("/ping")
    def ping():
        return {"ok": True}

    client = TestClient(rate_limited_app)
    for _ in range(5):
        assert client.get("/ping").status_code == 200
    assert client.get("/ping").status_code == 429
