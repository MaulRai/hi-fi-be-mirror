from typing import Any

from fastapi.testclient import TestClient

from main import app


class _FakeSearchService:
    def __init__(self) -> None:
        self.last_call: dict[str, Any] = {}

    def advanced_search(self, **kwargs):
        self.last_call = kwargs
        return {"query": kwargs["query"], "total": 0, "results": []}


def test_owasp_a03_injection_validation():
    """A03: Injection/ReDoS mitigation via schema validation and safe handling."""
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
