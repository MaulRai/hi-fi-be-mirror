from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.schemas.search import AdvancedSearchResponse, RelatedPage
from v1.routers.search import get_search_service, router


class FakeSearchService:
    def advanced_search(
        self, query: str, top_k: int, include_without_tautan: bool
    ) -> AdvancedSearchResponse:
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
