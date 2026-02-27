from unittest.mock import MagicMock

from core.schemas.search import AdvancedSearchResponse
from core.services.neo4j_service import RetrievedNode
from core.services import search_service as search_module


RESERVED_FIXTURE = {
    "jurusan": {
        "sarjana": {
            "ilmu komputer": "https://cs.ui.ac.id/sarjana-ilmu-komputer/",
            "sistem informasi": "https://cs.ui.ac.id/sarjana-sistem-informasi/",
            "teknologi informasi": "https://cs.ui.ac.id/sarjana-teknologi-informasi/",
        },
        "magister": {
            "ilmu komputer": "https://cs.ui.ac.id/magister-ilmu-komputer/",
            "teknologi informasi": "https://cs.ui.ac.id/magister-teknologi-informasi/",
        },
        "doktor": {
            "ilmu komputer": "https://cs.ui.ac.id/doktor-ilmu-komputer/",
        },
    },
    "beasiswa": "https://cs.ui.ac.id/beasiswa/",
}

COMMON_FIXTURE = {
    "ilmu komputer": ["ik", "ilkom", "computer science"],
    "teknologi informasi": ["ti", "it", "information technology"],
    "sistem informasi": ["si", "sisfor", "information systems"],
}


def _patch_intent_files(monkeypatch):
    def fake_loader(filename: str):
        if filename == "reserved.json":
            return RESERVED_FIXTURE
        if filename == "common.json":
            return COMMON_FIXTURE
        return {}

    monkeypatch.setattr(search_module.SearchService, "_load_json_context", staticmethod(fake_loader))


class TestSearchService:
    def test_normalize_snippet(self):
        short = search_module.SearchService._normalize_snippet("  halo   dunia  ")
        assert short == "halo dunia"

        long_text = "kata " * 80
        normalized = search_module.SearchService._normalize_snippet(long_text, max_len=30)
        assert normalized.endswith("...")
        assert len(normalized) <= 33

    def test_merge_candidates_dedup_and_filter(self):
        service = search_module.SearchService.__new__(search_module.SearchService)

        candidates = [
            RetrievedNode(
                title="A",
                tautan="https://a",
                snippet="first snippet",
                labels=["Berita"],
                score=0.7,
                matched_by="vector",
            ),
            RetrievedNode(
                title="A duplicate",
                tautan="https://a",
                snippet="second snippet",
                labels=["Berita", "Extra"],
                score=0.9,
                matched_by="keyword",
            ),
            RetrievedNode(
                title="No Link",
                tautan="",
                snippet="nolink",
                labels=["Misc"],
                score=0.6,
                matched_by="vector",
            ),
        ]

        merged_no_empty = service._merge_candidates(candidates, include_without_tautan=False)
        assert len(merged_no_empty) == 1
        assert merged_no_empty[0].tautan == "https://a"
        assert merged_no_empty[0].score == 0.9
        assert merged_no_empty[0].matched_by == "keyword+vector"

        merged_with_empty = service._merge_candidates(candidates, include_without_tautan=True)
        assert len(merged_with_empty) == 2

    def test_advanced_search_orchestration(self, monkeypatch):
        fake_embeddings = MagicMock()
        fake_embeddings.embed_query.return_value = [0.1, 0.2]

        fake_neo4j_service = MagicMock()
        fake_neo4j_service.vector_search.return_value = [
            RetrievedNode(
                title="Beasiswa",
                tautan="https://beasiswa",
                snippet="info beasiswa",
                labels=["Beasiswa"],
                score=0.95,
                matched_by="vector",
            )
        ]
        fake_neo4j_service.keyword_search.return_value = [
            RetrievedNode(
                title="Beasiswa",
                tautan="https://beasiswa",
                snippet="info beasiswa",
                labels=["Beasiswa"],
                score=0.35,
                matched_by="keyword",
            )
        ]

        monkeypatch.setattr(search_module, "HuggingFaceEmbeddings", MagicMock(return_value=fake_embeddings))
        monkeypatch.setattr(search_module, "get_neo4j_connection", MagicMock(return_value=MagicMock()))
        monkeypatch.setattr(search_module, "Neo4jService", MagicMock(return_value=fake_neo4j_service))
        _patch_intent_files(monkeypatch)

        service = search_module.SearchService()
        response = service.advanced_search("informasi laboratorium", top_k=5, include_without_tautan=False)

        assert isinstance(response, AdvancedSearchResponse)
        assert response.total == 1
        assert response.results[0].title == "Beasiswa"

        fake_neo4j_service.vector_search.assert_called_once()
        vector_call = fake_neo4j_service.vector_search.call_args.kwargs
        assert vector_call["top_k_per_index"] == 5

        fake_neo4j_service.keyword_search.assert_called_once_with(query_text="informasi laboratorium", limit=20)

    def test_reserved_specific_program_is_ranked_first(self, monkeypatch):
        fake_embeddings = MagicMock()
        fake_embeddings.embed_query.return_value = [0.1, 0.2]

        fake_neo4j_service = MagicMock()
        fake_neo4j_service.vector_search.return_value = [
            RetrievedNode(
                title="Other Result",
                tautan="https://example.com/other",
                snippet="other",
                labels=["Berita"],
                score=0.99,
                matched_by="vector",
            )
        ]
        fake_neo4j_service.keyword_search.return_value = []

        monkeypatch.setattr(search_module, "HuggingFaceEmbeddings", MagicMock(return_value=fake_embeddings))
        monkeypatch.setattr(search_module, "get_neo4j_connection", MagicMock(return_value=MagicMock()))
        monkeypatch.setattr(search_module, "Neo4jService", MagicMock(return_value=fake_neo4j_service))
        _patch_intent_files(monkeypatch)

        service = search_module.SearchService()
        response = service.advanced_search("sarjana ilmu komputer", top_k=3, include_without_tautan=False)

        assert response.total >= 1
        assert response.results[0].tautan == "https://cs.ui.ac.id/sarjana-ilmu-komputer/"
        assert response.results[0].matched_by == "reserved"

    def test_reserved_major_returns_three_tiers_when_topk_three(self, monkeypatch):
        fake_embeddings = MagicMock()
        fake_embeddings.embed_query.return_value = [0.1, 0.2]

        fake_neo4j_service = MagicMock()
        fake_neo4j_service.vector_search.return_value = []
        fake_neo4j_service.keyword_search.return_value = []

        monkeypatch.setattr(search_module, "HuggingFaceEmbeddings", MagicMock(return_value=fake_embeddings))
        monkeypatch.setattr(search_module, "get_neo4j_connection", MagicMock(return_value=MagicMock()))
        monkeypatch.setattr(search_module, "Neo4jService", MagicMock(return_value=fake_neo4j_service))
        _patch_intent_files(monkeypatch)

        service = search_module.SearchService()
        response = service.advanced_search("ilmu komputer", top_k=3, include_without_tautan=False)

        assert response.total == 3
        assert [r.tautan for r in response.results] == [
            "https://cs.ui.ac.id/sarjana-ilmu-komputer/",
            "https://cs.ui.ac.id/magister-ilmu-komputer/",
            "https://cs.ui.ac.id/doktor-ilmu-komputer/",
        ]

    def test_get_search_service_singleton(self, monkeypatch):
        monkeypatch.setattr(search_module, "_search_service", None)
        monkeypatch.setattr(search_module, "SearchService", MagicMock(side_effect=[MagicMock(), MagicMock()]))

        first = search_module.get_search_service()
        second = search_module.get_search_service()

        assert first is second
        assert search_module.SearchService.call_count == 1
