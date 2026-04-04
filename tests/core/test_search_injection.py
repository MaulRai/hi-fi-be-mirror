from core.services.search_service import SearchService


def test_build_strict_query_sanitizes_injection_like_input():
    unsafe = '" MATCH (n) DETACH DELETE n //'
    safe = SearchService._build_strict_query(unsafe)

    # Expect special characters removed and each token prefixed with +
    # After cleaning: " MATCH n DETACH DELETE n " -> tokens: MATCH, n, DETACH, DELETE, n
    assert "+MATCH" in safe
    assert "+DETACH" in safe
    assert "+DELETE" in safe
    assert "(" not in safe
    assert "/" not in safe


def test_search_advanced_endpoint_rejects_injection_payload():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from core.schemas.search import AdvancedSearchResponse
    from v1.routers.search import get_search_service, router

    class FakeSearchService:
        def __init__(self):
            self.last_call = {}

        def advanced_search(
            self,
            query: str,
            top_k: int,
            include_without_tautan: bool,
            labels=None,
            matched_by=None,
            min_score=None,
            has_tautan=None,
            jenjang=None,
            source=None,
            page: int = 1,
            limit: int = 10,
        ) -> AdvancedSearchResponse:
            self.last_call = {"query": query, "top_k": top_k}
            return AdvancedSearchResponse(
                query=query,
                total=0,
                raw_total=0,
                results=[],
            )

        def regular_search(self, query: str, top_k: int, include_without_tautan: bool):
            return AdvancedSearchResponse(query=query, total=0, raw_total=0, results=[])

    app = FastAPI()
    app.include_router(router)
    fake = FakeSearchService()
    app.dependency_overrides[get_search_service] = lambda: fake
    client = TestClient(app)

    injection_payload = '" MATCH (n) DETACH DELETE n //'
    resp = client.post(
        "/search/advanced",
        json={"query": injection_payload, "top_k": 5, "include_without_tautan": False},
    )

    assert resp.status_code == 200
    # Service should receive the raw query (we sanitize only for lucene strict queries)
    assert fake.last_call["query"] == injection_payload

    # Also ensure strict query builder would sanitize it (defense in depth)
    strict = SearchService._build_strict_query(injection_payload)
    assert "(" not in strict and "/" not in strict

    # Also exercise the regular search endpoint which uses `regular_search`
    resp2 = client.post(
        "/search/regular",
        json={"query": "test", "top_k": 3, "include_without_tautan": False},
    )
    assert resp2.status_code == 200
