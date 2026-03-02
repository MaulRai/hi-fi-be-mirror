# ruff: noqa: E501

from unittest.mock import MagicMock
import json

from core.schemas.search import AdvancedSearchResponse
from core.schemas.search import RegularSearchResponse
from core.schemas.search import RelatedPage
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
    def test_embeddings_initialized_lazily(self, monkeypatch):
        embeddings_ctor = MagicMock()
        fake_neo4j_service = MagicMock()
        monkeypatch.setattr(search_module, "HuggingFaceEmbeddings", embeddings_ctor)
        monkeypatch.setattr(search_module, "get_neo4j_connection", MagicMock(return_value=MagicMock()))
        monkeypatch.setattr(search_module, "Neo4jService", MagicMock(return_value=fake_neo4j_service))
        _patch_intent_files(monkeypatch)

        service = search_module.SearchService()
        assert embeddings_ctor.call_count == 0

    def test_regular_search_does_not_initialize_embeddings(self, monkeypatch):
        embeddings_ctor = MagicMock()
        fake_neo4j_service = MagicMock()
        fake_neo4j_service.keyword_search.return_value = [
            RetrievedNode(
                title="Layanan Mahasiswa",
                tautan="https://example.com/layanan",
                snippet="layanan kampus",
                labels=["LayananMahasiswaItem"],
                score=0.35,
                matched_by="keyword",
            )
        ]

        monkeypatch.setattr(search_module, "HuggingFaceEmbeddings", embeddings_ctor)
        monkeypatch.setattr(search_module, "get_neo4j_connection", MagicMock(return_value=MagicMock()))
        monkeypatch.setattr(search_module, "Neo4jService", MagicMock(return_value=fake_neo4j_service))
        _patch_intent_files(monkeypatch)

        service = search_module.SearchService()
        response = service.regular_search("layanan", top_k=5, include_without_tautan=False)

        assert isinstance(response, RegularSearchResponse)
        assert response.total == 1
        assert embeddings_ctor.call_count == 0

    def test_load_json_context_non_dict_and_exceptions(self, monkeypatch):
        class DummyPath:
            def __truediv__(self, _):
                return self

            def open(self, *args, **kwargs):
                raise FileNotFoundError()

        monkeypatch.setattr(search_module, "Path", type("P", (), {"__module__": "x", "resolve": lambda self: None}))

        # FileNotFoundError branch
        monkeypatch.setattr(
            search_module,
            "Path",
            type(
                "FakePath",
                (),
                {
                    "__init__": lambda self, *a, **k: None,
                    "resolve": lambda self: type("R", (), {"parents": [None, None, DummyPath()]})(),
                },
            ),
        )
        assert search_module.SearchService._load_json_context("missing.json") == {}

        # json.JSONDecodeError branch
        class DecodeErrPath:
            def __truediv__(self, _):
                return self

            def open(self, *args, **kwargs):
                class Ctx:
                    def __enter__(self_inner):
                        return self_inner

                    def __exit__(self_inner, exc_type, exc_val, exc_tb):
                        return False

                    def read(self_inner):
                        return "{"

                return Ctx()

        monkeypatch.setattr(
            search_module,
            "Path",
            type(
                "FakePath2",
                (),
                {
                    "__init__": lambda self, *a, **k: None,
                    "resolve": lambda self: type("R", (), {"parents": [None, None, DecodeErrPath()]})(),
                },
            ),
        )
        original_json_load = search_module.json.load
        monkeypatch.setattr(search_module.json, "load", lambda *_: (_ for _ in ()).throw(json.JSONDecodeError("x", "x", 0)))
        assert search_module.SearchService._load_json_context("bad.json") == {}
        monkeypatch.setattr(search_module.json, "load", original_json_load)

        # non-dict JSON branch
        class OkPath:
            def __truediv__(self, _):
                return self

            def open(self, *args, **kwargs):
                class Ctx:
                    def __enter__(self_inner):
                        return self_inner

                    def __exit__(self_inner, exc_type, exc_val, exc_tb):
                        return False

                return Ctx()

        monkeypatch.setattr(
            search_module,
            "Path",
            type(
                "FakePath3",
                (),
                {
                    "__init__": lambda self, *a, **k: None,
                    "resolve": lambda self: type("R", (), {"parents": [None, None, OkPath()]})(),
                },
            ),
        )
        monkeypatch.setattr(search_module.json, "load", lambda *_: [1, 2, 3])
        assert search_module.SearchService._load_json_context("list.json") == {}

    def test_contains_phrase_or_typo_branches(self):
        svc = search_module.SearchService

        assert svc._contains_phrase_or_typo("", "") is False
        assert svc._contains_phrase_or_typo("sarjana ilmu komputer", "ilmu komputer") is True
        assert svc._contains_phrase_or_typo("informasi laboratorium", "si") is False
        assert svc._contains_phrase_or_typo("magiste ilmu komputer", "magister") is True

    def test_get_aliases_for_major_list_and_str(self):
        service = search_module.SearchService.__new__(search_module.SearchService)
        service._common_aliases = {
            "ilmu komputer": ["ik", "ilkom"],
            "sistem informasi": "si",
        }

        assert service._get_aliases_for_major("ilmu komputer") == ["ilmu komputer", "ik", "ilkom"]
        assert service._get_aliases_for_major("sistem informasi") == ["sistem informasi", "si"]
        assert service._get_aliases_for_major("unknown") == ["unknown"]

    def test_match_reserved_general_and_empty_query(self):
        service = search_module.SearchService.__new__(search_module.SearchService)
        service._reserved_data = RESERVED_FIXTURE
        service._common_aliases = COMMON_FIXTURE

        empty = service._match_reserved("   ")
        assert empty == []

        general = service._match_reserved("info beasiswa")
        assert len(general) == 1
        assert general[0].tautan == "https://cs.ui.ac.id/beasiswa/"
        assert general[0].matched_by == "reserved"

    def test_match_reserved_jenjang_only_and_non_dict_branch(self):
        service = search_module.SearchService.__new__(search_module.SearchService)
        service._reserved_data = RESERVED_FIXTURE
        service._common_aliases = COMMON_FIXTURE

        # jenjang-only should include all available majors in that jenjang
        results = service._match_reserved("sarjana")
        tautans = [r.tautan for r in results]
        assert "https://cs.ui.ac.id/sarjana-ilmu-komputer/" in tautans
        assert "https://cs.ui.ac.id/sarjana-sistem-informasi/" in tautans
        assert "https://cs.ui.ac.id/sarjana-teknologi-informasi/" in tautans

        # non-dict jurusan branch
        service._reserved_data = {"jurusan": "invalid"}
        assert service._match_reserved_jurusan("sarjana") == []

    def test_combine_reserved_and_hybrid_dedup_and_topk(self):
        service = search_module.SearchService.__new__(search_module.SearchService)

        reserved = [
            RelatedPage(
                title="Reserved A",
                tautan="https://a",
                score=2.0,
                labels=["ReservedIntent"],
                snippet="a",
                matched_by="reserved",
            ),
            RelatedPage(
                title="Reserved Dup",
                tautan="https://a",
                score=1.9,
                labels=["ReservedIntent"],
                snippet="dup",
                matched_by="reserved",
            ),
        ]
        hybrid = [
            RelatedPage(
                title="Hybrid Dup",
                tautan="https://a",
                score=0.9,
                labels=["Berita"],
                snippet="dup",
                matched_by="vector",
            ),
            RelatedPage(
                title="Hybrid B",
                tautan="https://b",
                score=0.8,
                labels=["Berita"],
                snippet="b",
                matched_by="vector",
            ),
        ]

        result = service._combine_reserved_and_hybrid(reserved=reserved, hybrid=hybrid, top_k=2)
        assert len(result) == 2
        assert result[0].tautan == "https://a"
        assert result[1].tautan == "https://b"

    def test_contains_phrase_or_typo_short_window_false(self):
        svc = search_module.SearchService
        assert svc._contains_phrase_or_typo("ik", "ilmu komputer") is False

    def test_match_reserved_jurusan_skips_duplicate_major_and_empty_url(self):
        service = search_module.SearchService.__new__(search_module.SearchService)
        service._common_aliases = {"ilmu komputer": ["ik"]}
        service._reserved_data = {
            "jurusan": {
                "sarjana": {
                    "ilmu komputer": "https://cs.ui.ac.id/sarjana-ilmu-komputer/",
                },
                "magister": {
                    "ilmu komputer": "",
                },
                "doktor": {
                    "ilmu komputer": "https://cs.ui.ac.id/doktor-ilmu-komputer/",
                },
            }
        }

        results = service._match_reserved_jurusan("ilmu komputer")
        tautans = [r.tautan for r in results]
        assert tautans == [
            "https://cs.ui.ac.id/sarjana-ilmu-komputer/",
            "https://cs.ui.ac.id/doktor-ilmu-komputer/",
        ]

    def test_match_reserved_general_skips_non_string_entries(self):
        service = search_module.SearchService.__new__(search_module.SearchService)
        service._reserved_data = {
            "jurusan": {},
            "beasiswa": "https://cs.ui.ac.id/beasiswa/",
            123: "https://invalid-key-type",
            "invalid_url_type": {"x": "y"},
        }

        results = service._match_reserved_general("beasiswa")
        assert len(results) == 1
        assert results[0].tautan == "https://cs.ui.ac.id/beasiswa/"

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

    def test_regular_search_uses_lexical_only(self, monkeypatch):
        fake_embeddings = MagicMock()
        fake_embeddings.embed_query.return_value = [0.1, 0.2]

        fake_neo4j_service = MagicMock()
        fake_neo4j_service.vector_search.return_value = [
            RetrievedNode(
                title="Should Not Be Used",
                tautan="https://unused",
                snippet="unused",
                labels=["Berita"],
                score=0.99,
                matched_by="vector",
            )
        ]
        fake_neo4j_service.keyword_search.return_value = [
            RetrievedNode(
                title="Layanan Mahasiswa",
                tautan="https://example.com/layanan",
                snippet="layanan kampus",
                labels=["LayananMahasiswaItem"],
                score=0.35,
                matched_by="keyword",
            )
        ]

        monkeypatch.setattr(search_module, "HuggingFaceEmbeddings", MagicMock(return_value=fake_embeddings))
        monkeypatch.setattr(search_module, "get_neo4j_connection", MagicMock(return_value=MagicMock()))
        monkeypatch.setattr(search_module, "Neo4jService", MagicMock(return_value=fake_neo4j_service))
        _patch_intent_files(monkeypatch)

        service = search_module.SearchService()
        response = service.regular_search("layanan", top_k=5, include_without_tautan=False)

        assert isinstance(response, RegularSearchResponse)
        assert response.total == 1
        assert response.results[0].title == "Layanan Mahasiswa"

        fake_neo4j_service.keyword_search.assert_called_once_with(query_text="layanan", limit=20)
        fake_neo4j_service.vector_search.assert_not_called()
        fake_embeddings.embed_query.assert_not_called()

    def test_get_search_service_singleton(self, monkeypatch):
        monkeypatch.setattr(search_module, "_search_service", None)
        monkeypatch.setattr(search_module, "SearchService", MagicMock(side_effect=[MagicMock(), MagicMock()]))

        first = search_module.get_search_service()
        second = search_module.get_search_service()

        assert first is second
        assert search_module.SearchService.call_count == 1
