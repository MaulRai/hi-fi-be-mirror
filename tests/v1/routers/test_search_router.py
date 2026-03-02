# ruff: noqa: E501

from fastapi import FastAPI
from fastapi.testclient import TestClient

<<<<<<< HEAD
from core.schemas.search import AdvancedSearchResponse, RelatedPage
from v1.routers.search import get_search_service, router
=======
from core.schemas.search import AdvancedSearchResponse, RegularSearchResponse, RelatedPage
from v1.routers.search import router, get_search_service

>>>>>>> 11c153935b9f1c29d2327c89d6da981c5d6a1df1

class FakeSearchService:
    """Menangkap semua argumen yang diterima agar bisa diinspeksi oleh test."""

    def __init__(self):
        self.last_call: dict = {}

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
        self.last_call = {
            "query": query,
            "top_k": top_k,
            "include_without_tautan": include_without_tautan,
            "labels": labels,
            "matched_by": matched_by,
            "min_score": min_score,
            "has_tautan": has_tautan,
            "jenjang": jenjang,
            "source": source,
            "page": page,
            "limit": limit,
        }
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

<<<<<<< HEAD
def _make_client(fake_service: FakeSearchService) -> TestClient:
=======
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
>>>>>>> 11c153935b9f1c29d2327c89d6da981c5d6a1df1
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_search_service] = lambda: fake_service
    return TestClient(app)

def test_search_advanced_endpoint_success():
    fake = FakeSearchService()
    client = _make_client(fake)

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
    fake = FakeSearchService()
    client = _make_client(fake)

    response = client.post("/search/advanced", json={"query": "a"})

    assert response.status_code == 422

<<<<<<< HEAD
class TestSearchRouterNewFields:
    """Verifikasi bahwa filter baru diterima oleh endpoint dan diteruskan ke service."""

    def test_labels_forwarded_to_service(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "labels": ["Beasiswa", "Akademik"]},
        )

        assert response.status_code == 200
        assert fake.last_call["labels"] == ["Beasiswa", "Akademik"]

    def test_labels_omitted_defaults_to_none(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post("/search/advanced", json={"query": "beasiswa"})

        assert response.status_code == 200
        assert fake.last_call["labels"] is None

    def test_labels_empty_list_becomes_none(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "labels": []},
        )

        assert response.status_code == 200
        assert fake.last_call["labels"] is None

    def test_matched_by_vector_forwarded(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "matched_by": "vector"},
        )

        assert response.status_code == 200
        assert fake.last_call["matched_by"] == "vector"

    def test_matched_by_keyword_forwarded(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "matched_by": "keyword"},
        )

        assert response.status_code == 200
        assert fake.last_call["matched_by"] == "keyword"

    def test_matched_by_hybrid_forwarded(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "matched_by": "hybrid"},
        )

        assert response.status_code == 200
        assert fake.last_call["matched_by"] == "hybrid"

    def test_matched_by_invalid_value_rejected(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "matched_by": "fuzzy"},
        )

        assert response.status_code == 422

    def test_matched_by_omitted_defaults_to_none(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post("/search/advanced", json={"query": "beasiswa"})

        assert response.status_code == 200
        assert fake.last_call["matched_by"] is None

    def test_min_score_forwarded(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "min_score": 0.75},
        )

        assert response.status_code == 200
        assert fake.last_call["min_score"] == 0.75

    def test_min_score_zero_accepted_and_forwarded(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "min_score": 0.0},
        )

        assert response.status_code == 200
        assert fake.last_call["min_score"] == 0.0

    def test_min_score_one_accepted_and_forwarded(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "min_score": 1.0},
        )

        assert response.status_code == 200
        assert fake.last_call["min_score"] == 1.0

    def test_min_score_below_zero_rejected(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "min_score": -0.1},
        )

        assert response.status_code == 422

    def test_min_score_above_one_rejected(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "min_score": 1.1},
        )

        assert response.status_code == 422

    def test_min_score_omitted_defaults_to_none(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post("/search/advanced", json={"query": "beasiswa"})

        assert response.status_code == 200
        assert fake.last_call["min_score"] is None

    def test_has_tautan_true_forwarded(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "has_tautan": True},
        )

        assert response.status_code == 200
        assert fake.last_call["has_tautan"] is True

    def test_has_tautan_false_forwarded(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "has_tautan": False},
        )

        assert response.status_code == 200
        assert fake.last_call["has_tautan"] is False

    def test_has_tautan_omitted_defaults_to_none(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post("/search/advanced", json={"query": "beasiswa"})

        assert response.status_code == 200
        assert fake.last_call["has_tautan"] is None

    def test_jenjang_forwarded(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "jenjang": "S1"},
        )

        assert response.status_code == 200
        assert fake.last_call["jenjang"] == "S1"

    def test_jenjang_all_valid_values_accepted(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        for jenjang in ("S1", "S2", "S3", "sarjana", "magister", "doktor"):
            response = client.post(
                "/search/advanced",
                json={"query": "beasiswa", "jenjang": jenjang},
            )
            assert response.status_code == 200, f"jenjang={jenjang!r} harus diterima"
            assert fake.last_call["jenjang"] == jenjang

    def test_jenjang_invalid_value_rejected(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "jenjang": "S4"},
        )

        assert response.status_code == 422

    def test_jenjang_omitted_defaults_to_none(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post("/search/advanced", json={"query": "beasiswa"})

        assert response.status_code == 200
        assert fake.last_call["jenjang"] is None

    def test_source_forwarded(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "source": "cs.ui.ac.id"},
        )

        assert response.status_code == 200
        assert fake.last_call["source"] == "cs.ui.ac.id"

    def test_source_empty_string_becomes_none(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "source": ""},
        )

        assert response.status_code == 200
        assert fake.last_call["source"] is None

    def test_source_omitted_defaults_to_none(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post("/search/advanced", json={"query": "beasiswa"})

        assert response.status_code == 200
        assert fake.last_call["source"] is None

    def test_all_filters_forwarded_together(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        payload = {
            "query": "beasiswa",
            "top_k": 10,
            "include_without_tautan": True,
            "labels": ["Beasiswa"],
            "matched_by": "hybrid",
            "min_score": 0.6,
            "has_tautan": True,
            "jenjang": "S1",
            "source": "cs.ui.ac.id",
        }
        response = client.post("/search/advanced", json=payload)

        assert response.status_code == 200
        call = fake.last_call
        assert call["query"] == "beasiswa"
        assert call["top_k"] == 10
        assert call["include_without_tautan"] is True
        assert call["labels"] == ["Beasiswa"]
        assert call["matched_by"] == "hybrid"
        assert call["min_score"] == 0.6
        assert call["has_tautan"] is True
        assert call["jenjang"] == "S1"
        assert call["source"] == "cs.ui.ac.id"

    def test_all_filters_omitted_all_default_to_none(self):
        """Payload minimal → semua filter baru None, base fields pakai default schema."""
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post("/search/advanced", json={"query": "beasiswa"})

        assert response.status_code == 200
        call = fake.last_call
        assert call["labels"] is None
        assert call["matched_by"] is None
        assert call["min_score"] is None
        assert call["has_tautan"] is None
        assert call["jenjang"] is None
        assert call["source"] is None

    def test_response_shape_unchanged_with_filters(self):
        """Penambahan filter tidak mengubah struktur JSON response."""
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "labels": ["Beasiswa"], "min_score": 0.5},
        )

        assert response.status_code == 200
        payload = response.json()
        assert "query" in payload
        assert "total" in payload
        assert "results" in payload
        result = payload["results"][0]
        assert "title" in result
        assert "tautan" in result
        assert "score" in result
        assert "labels" in result
        assert "snippet" in result
        assert "matched_by" in result

class TestSearchRouterPagination:
    """Verifikasi bahwa page dan limit diterima endpoint dan diteruskan ke service."""

    def test_page_forwarded_to_service(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "page": 3},
        )

        assert response.status_code == 200
        assert fake.last_call["page"] == 3

    def test_limit_forwarded_to_service(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "limit": 25},
        )

        assert response.status_code == 200
        assert fake.last_call["limit"] == 25

    def test_page_and_limit_forwarded_together(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "page": 2, "limit": 50},
        )

        assert response.status_code == 200
        assert fake.last_call["page"] == 2
        assert fake.last_call["limit"] == 50

    def test_page_omitted_defaults_forwarded(self):
        """Saat page tidak dikirim, default schema (1) tetap diteruskan ke service."""
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post("/search/advanced", json={"query": "beasiswa"})

        assert response.status_code == 200
        assert fake.last_call["page"] == 1

    def test_limit_omitted_defaults_forwarded(self):
        """Saat limit tidak dikirim, default schema (10) tetap diteruskan ke service."""
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post("/search/advanced", json={"query": "beasiswa"})

        assert response.status_code == 200
        assert fake.last_call["limit"] == 10

    def test_page_zero_rejected(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "page": 0},
        )

        assert response.status_code == 422

    def test_limit_zero_rejected(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "limit": 0},
        )

        assert response.status_code == 422

    def test_limit_exceeds_max_rejected(self):
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={"query": "beasiswa", "limit": 101},
        )

        assert response.status_code == 422

    def test_pagination_combined_with_filters(self):
        """page/limit bisa digabung dengan filter lain sekaligus."""
        fake = FakeSearchService()
        client = _make_client(fake)

        response = client.post(
            "/search/advanced",
            json={
                "query": "beasiswa",
                "page": 2,
                "limit": 20,
                "labels": ["Beasiswa"],
                "matched_by": "hybrid",
            },
        )

        assert response.status_code == 200
        assert fake.last_call["page"] == 2
        assert fake.last_call["limit"] == 20
        assert fake.last_call["labels"] == ["Beasiswa"]
        assert fake.last_call["matched_by"] == "hybrid"
=======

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
>>>>>>> 11c153935b9f1c29d2327c89d6da981c5d6a1df1
