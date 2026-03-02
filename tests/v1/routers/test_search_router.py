# ruff: noqa: E501

from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.schemas.search import AdvancedSearchResponse, RegularSearchResponse, RelatedPage
from v1.routers.search import router, get_search_service


class FakeSearchService:
    def advanced_search(self, query: str, top_k: int, include_without_tautan: bool) -> AdvancedSearchResponse:
        return AdvancedSearchResponse(
            query=query,
            total=1,
            results=[
                RelatedPage(
                    title="Hasil",
                    tautan="https://example.com",
                    score=0.91,
                    labels=["Berita"],
                    snippet="Ringkas",
                    matched_by="vector",
                )
            ],
        )

    def regular_search(self, query: str, top_k: int, include_without_tautan: bool) -> RegularSearchResponse:
        return RegularSearchResponse(
            query=query,
            total=1,
            results=[
                RelatedPage(
                    title="Hasil Lexical",
                    tautan="https://example.com/lexical",
                    score=0.35,
                    labels=["LayananMahasiswaItem"],
                    snippet="Ringkas lexical",
                    matched_by="keyword",
                )
            ],
        )


def test_search_advanced_endpoint_success():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_search_service] = lambda: FakeSearchService()

    client = TestClient(app)
    response = client.post(
        "/search/advanced",
        json={"query": "beasiswa", "top_k": 5, "include_without_tautan": False},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["query"] == "beasiswa"
    assert payload["total"] == 1
    assert payload["results"][0]["title"] == "Hasil"


def test_search_advanced_endpoint_validation_error():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_search_service] = lambda: FakeSearchService()

    client = TestClient(app)
    response = client.post("/search/advanced", json={"query": "a"})

    assert response.status_code == 422


def test_search_regular_endpoint_success():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_search_service] = lambda: FakeSearchService()

    client = TestClient(app)
    response = client.post(
        "/search/regular",
        json={"query": "layanan", "top_k": 5, "include_without_tautan": False},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["query"] == "layanan"
    assert payload["total"] == 1
    assert payload["results"][0]["title"] == "Hasil Lexical"


def test_search_regular_endpoint_validation_error():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_search_service] = lambda: FakeSearchService()

    client = TestClient(app)
    response = client.post("/search/regular", json={"query": "a"})

    assert response.status_code == 422
