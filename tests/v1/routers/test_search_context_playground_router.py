import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.schemas.search import RelatedPage
from core.services.neo4j_service import RetrievedNode
from v1.routers.search_context_playground import get_search_service, router


class _FakeEmbeddings:
    def embed_query(self, query: str) -> list[float]:
        return [0.11, 0.22]


class _FakeNeo4jService:
    def __init__(self) -> None:
        self.vector_call: dict = {}
        self.keyword_call: dict = {}

    def vector_search(
        self, embedding: list[float], top_k_per_index: int
    ) -> list[RetrievedNode]:
        self.vector_call = {
            "embedding": embedding,
            "top_k_per_index": top_k_per_index,
        }
        return [
            RetrievedNode(
                title="Chunk A",
                tautan="https://example.com/a",
                snippet="snippet a",
                labels=["Akreditasi"],
                score=0.9,
                matched_by="vector",
            )
        ]

    def keyword_search(self, query_text: str, limit: int) -> list[RetrievedNode]:
        self.keyword_call = {
            "query_text": query_text,
            "limit": limit,
        }
        return [
            RetrievedNode(
                title="Chunk B",
                tautan="https://example.com/b",
                snippet="snippet b",
                labels=["Beasiswa"],
                score=0.6,
                matched_by="keyword",
            )
        ]


class FakeSearchService:
    def __init__(self) -> None:
        self.neo4j_service = _FakeNeo4jService()
        self.parse_filters_call: dict = {}

    def _parse_filters(self, **kwargs):
        self.parse_filters_call = kwargs
        return {"normalized": True}

    def _match_reserved(self, query: str):
        if "beasiswa" in query.lower():
            return [
                RelatedPage(
                    title="Beasiswa",
                    tautan="https://example.com/beasiswa",
                    score=1.0,
                    labels=["ReservedIntent"],
                    snippet="reserved",
                    matched_by="reserved",
                )
            ]
        return []

    def _get_embeddings(self):
        return _FakeEmbeddings()

    def _execute_adaptive_retrieval(self, query: str, top_k: int):
        # Memisahkan mock _execute_adaptive_retrieval ke layanan palsu agar tests lolos
        eb = self._get_embeddings().embed_query(query)
        v = self.neo4j_service.vector_search(eb, min(max(top_k, 3), 10))
        k = self.neo4j_service.keyword_search(query, top_k * 4)
        return v, k

    def _merge_candidates(self, candidates, include_without_tautan: bool):
        return [
            RelatedPage(
                title="Merged",
                tautan="https://example.com/merged",
                score=0.88,
                labels=["Merged"],
                snippet="merged snippet",
                matched_by="keyword+vector",
            )
        ]

    def _combine_reserved_and_hybrid(self, reserved, hybrid):
        return [*reserved, *hybrid]

    def _apply_filters(self, pages, filters):
        return pages

    def _paginate_results(self, items, page: int, limit: int):
        start = (page - 1) * limit
        end = start + limit
        return items[start:end]


def _make_client(fake_service: FakeSearchService) -> TestClient:
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_search_service] = lambda: fake_service
    return TestClient(app)


def test_context_playground_raw_success_and_counts():
    fake = FakeSearchService()
    client = _make_client(fake)

    response = client.post(
        "/search-context-playground/raw",
        json={
            "query": "info beasiswa",
            "top_k": 5,
            "include_without_tautan": False,
            "page": 1,
            "limit": 10,
        },
    )

    assert response.status_code == 200
    payload = response.json()

    assert payload["query"] == "info beasiswa"
    assert payload["derived_limits"]["top_k_per_index"] == 5
    assert payload["derived_limits"]["keyword_limit"] == 20

    assert payload["counts"]["reserved"] == 1
    assert payload["counts"]["vector"] == 1
    assert payload["counts"]["keyword"] == 1
    assert payload["counts"]["merged"] == 1
    assert payload["counts"]["combined"] == 2
    assert payload["counts"]["paginated"] == 2

    assert payload["stages"]["vector_results"][0]["title"] == "Chunk A"
    assert payload["stages"]["keyword_results"][0]["title"] == "Chunk B"
    assert payload["stages"]["merged_results"][0]["title"] == "Merged"


def test_context_playground_raw_forwards_filter_and_query_params():
    fake = FakeSearchService()
    client = _make_client(fake)

    response = client.post(
        "/search-context-playground/raw",
        json={
            "query": "beasiswa fasilkom",
            "top_k": 7,
            "labels": ["Beasiswa"],
            "matched_by": "keyword",
            "min_score": 0.5,
            "has_tautan": True,
            "jenjang": "sarjana",
            "source": "cs.ui.ac.id",
            "page": 2,
            "limit": 1,
        },
    )

    assert response.status_code == 200

    assert fake.parse_filters_call["labels"] == ["Beasiswa"]
    assert fake.parse_filters_call["matched_by"] == "keyword"
    assert fake.parse_filters_call["min_score"] == pytest.approx(0.5)
    assert fake.parse_filters_call["has_tautan"] is True
    assert fake.parse_filters_call["jenjang"] == "sarjana"
    assert fake.parse_filters_call["source"] == "cs.ui.ac.id"

    assert fake.neo4j_service.vector_call["top_k_per_index"] == 7
    assert fake.neo4j_service.keyword_call["query_text"] == "beasiswa fasilkom"
    assert fake.neo4j_service.keyword_call["limit"] == 28

    payload = response.json()
    assert payload["counts"]["paginated"] == 1


def test_context_playground_raw_validation_error():
    fake = FakeSearchService()
    client = _make_client(fake)

    response = client.post(
        "/search-context-playground/raw",
        json={"query": "a"},
    )

    assert response.status_code == 422


def test_context_playground_raw_without_reserved_results():
    fake = FakeSearchService()
    client = _make_client(fake)

    response = client.post(
        "/search-context-playground/raw",
        json={
            "query": "info akademik",
            "top_k": 5,
            "include_without_tautan": False,
            "page": 1,
            "limit": 10,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["counts"]["reserved"] == 0
    assert payload["counts"]["merged"] == 1
    assert payload["counts"]["combined"] == 1
