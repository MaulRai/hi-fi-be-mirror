import json
from unittest.mock import MagicMock

import pytest

from core.schemas.search import (
    AdvancedSearchResponse,
    RegularSearchResponse,
    RelatedPage,
)
from core.services import search_service as search_module
from core.services.neo4j_service import RetrievedNode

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

    monkeypatch.setattr(
        search_module.SearchService, "_load_json_context", staticmethod(fake_loader)
    )


def _make_service(monkeypatch, *, vector_results=None, keyword_results=None):
    """Return a fully-patched SearchService instance."""
    monkeypatch.setenv("SEARCH_RAG_SOURCE", "GRAPH")

    fake_embeddings = MagicMock()
    fake_embeddings.embed_query.return_value = [0.1, 0.2]

    fake_neo4j = MagicMock()
    fake_neo4j.vector_search.return_value = vector_results or []
    fake_neo4j.keyword_search.return_value = keyword_results or []
    fake_neo4j.vector_search_chunks.return_value = vector_results or []
    fake_neo4j.keyword_search_chunks.return_value = keyword_results or []

    monkeypatch.setattr(
        search_module, "HuggingFaceEmbeddings", MagicMock(return_value=fake_embeddings)
    )
    monkeypatch.setattr(
        search_module, "get_neo4j_connection", MagicMock(return_value=MagicMock())
    )
    monkeypatch.setattr(
        search_module, "Neo4jService", MagicMock(return_value=fake_neo4j)
    )
    _patch_intent_files(monkeypatch)
    return search_module.SearchService(), fake_neo4j


def _node(
    title="Page",
    tautan="https://example.com",
    snippet="snippet",
    labels=None,
    score=0.8,
    matched_by="vector",
):
    return RetrievedNode(
        title=title,
        tautan=tautan,
        snippet=snippet,
        labels=labels or ["Berita"],
        score=score,
        matched_by=matched_by,
    )


def _make_nodes(specs: list[dict] | None) -> list[RetrievedNode]:
    if not specs:
        return []
    return [_node(**spec) for spec in specs]


def _run_search(
    monkeypatch,
    *,
    query: str = "x",
    top_k: int = 5,
    include_without_tautan: bool = False,
    vector_specs: list[dict] | None = None,
    keyword_specs: list[dict] | None = None,
    **filters,
):
    service, _ = _make_service(
        monkeypatch,
        vector_results=_make_nodes(vector_specs),
        keyword_results=_make_nodes(keyword_specs),
    )
    return service.advanced_search(
        query,
        top_k=top_k,
        include_without_tautan=include_without_tautan,
        **filters,
    )


def test_patch_intent_files_unknown_filename_returns_empty(monkeypatch):
    _patch_intent_files(monkeypatch)
    assert search_module.SearchService._load_json_context("unknown.json") == {}


class TestSearchService:
    def test_load_json_context_returns_dict(self, monkeypatch):
        class DictPath:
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
                "FakePathDict",
                (),
                {
                    "__init__": lambda self, *a, **k: None,
                    "resolve": lambda self: type(
                        "R", (), {"parents": [None, None, DictPath()]}
                    )(),
                },
            ),
        )
        monkeypatch.setattr(search_module.json, "load", lambda *_: {"ok": True})

        assert search_module.SearchService._load_json_context("reserved.json") == {
            "ok": True
        }

    def test_embeddings_initialized_lazily(self, monkeypatch):
        embeddings_ctor = MagicMock()
        fake_neo4j_service = MagicMock()
        monkeypatch.setattr(search_module, "HuggingFaceEmbeddings", embeddings_ctor)
        monkeypatch.setattr(
            search_module, "get_neo4j_connection", MagicMock(return_value=MagicMock())
        )
        monkeypatch.setattr(
            search_module, "Neo4jService", MagicMock(return_value=fake_neo4j_service)
        )
        _patch_intent_files(monkeypatch)

        search_module.SearchService()
        assert embeddings_ctor.call_count == 0

    def test_regular_search_does_not_initialize_embeddings(self, monkeypatch):
        monkeypatch.setenv("SEARCH_RAG_SOURCE", "GRAPH")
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
        monkeypatch.setattr(
            search_module, "get_neo4j_connection", MagicMock(return_value=MagicMock())
        )
        monkeypatch.setattr(
            search_module, "Neo4jService", MagicMock(return_value=fake_neo4j_service)
        )
        _patch_intent_files(monkeypatch)

        service = search_module.SearchService()
        response = service.regular_search(
            "layanan", top_k=5, include_without_tautan=False
        )

        assert isinstance(response, RegularSearchResponse)
        assert response.total == 1
        assert isinstance(response.raw_total, int)
        assert embeddings_ctor.call_count == 0

    def test_load_json_context_non_dict_and_exceptions(self, monkeypatch):
        class DummyPath:
            def __truediv__(self, _):
                return self

            def open(self, *args, **kwargs):
                raise FileNotFoundError()

        monkeypatch.setattr(
            search_module,
            "Path",
            type("P", (), {"__module__": "x", "resolve": lambda self: None}),
        )

        # FileNotFoundError branch
        monkeypatch.setattr(
            search_module,
            "Path",
            type(
                "FakePath",
                (),
                {
                    "__init__": lambda self, *a, **k: None,
                    "resolve": lambda self: type(
                        "R", (), {"parents": [None, None, DummyPath()]}
                    )(),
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
                    "resolve": lambda self: type(
                        "R", (), {"parents": [None, None, DecodeErrPath()]}
                    )(),
                },
            ),
        )

        # json.JSONDecodeError via real json.load on invalid JSON
        assert search_module.SearchService._load_json_context("bad-real.json") == {}

        original_json_load = search_module.json.load
        monkeypatch.setattr(
            search_module.json,
            "load",
            lambda *_: (_ for _ in ()).throw(json.JSONDecodeError("x", "x", 0)),
        )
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
                    "resolve": lambda self: type(
                        "R", (), {"parents": [None, None, OkPath()]}
                    )(),
                },
            ),
        )
        monkeypatch.setattr(search_module.json, "load", lambda *_: [1, 2, 3])
        assert search_module.SearchService._load_json_context("list.json") == {}

    def test_contains_phrase_or_typo_branches(self):
        svc = search_module.SearchService

        assert svc._contains_phrase_or_typo("", "") is False
        assert (
            svc._contains_phrase_or_typo("sarjana ilmu komputer", "ilmu komputer")
            is True
        )
        assert svc._contains_phrase_or_typo("informasi laboratorium", "si") is False
        assert svc._contains_phrase_or_typo("magiste ilmu komputer", "magister") is True

    def test_contains_phrase_or_typo_query_shorter_than_phrase(self):
        svc = search_module.SearchService
        assert svc._contains_phrase_or_typo("", "beasiswa") is False

    def test_get_aliases_for_major_list_and_str(self):
        service = search_module.SearchService.__new__(search_module.SearchService)
        service._common_aliases = {
            "ilmu komputer": ["ik", "ilkom"],
            "sistem informasi": "si",
        }

        assert service._get_aliases_for_major("ilmu komputer") == [
            "ilmu komputer",
            "ik",
            "ilkom",
        ]
        assert service._get_aliases_for_major("sistem informasi") == [
            "sistem informasi",
            "si",
        ]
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

    def test_match_reserved_jurusan_skips_non_dict_jenjang_and_non_str_major(self):
        service = search_module.SearchService.__new__(search_module.SearchService)
        service._common_aliases = {"ilmu komputer": ["ik"]}
        service._reserved_data = {
            "jurusan": {
                "sarjana": "invalid-map",
                "magister": {123: "https://bad-major-type", "ilmu komputer": ""},
            }
        }

        # Hits continue branches for non-dict jenjang map and non-string major key.
        assert service._match_reserved_jurusan("ilmu komputer") == []

    def test_match_reserved_jurusan_jenjang_branch_skips_non_dict_major_map(self):
        service = search_module.SearchService.__new__(search_module.SearchService)
        service._common_aliases = COMMON_FIXTURE
        service._reserved_data = {"jurusan": {"sarjana": "invalid-map"}}

        # query "sarjana" makes matched_jenjang true and triggers non-dict continue.
        assert service._match_reserved_jurusan("sarjana") == []

    def test_match_reserved_jurusan_only_for_simple_queries(self):
        service = search_module.SearchService.__new__(search_module.SearchService)
        service._reserved_data = RESERVED_FIXTURE
        service._common_aliases = COMMON_FIXTURE

        simple_results = service._match_reserved("jurusan sarjana sistem informasi")
        assert len(simple_results) >= 1
        assert simple_results[0].matched_by == "reserved"

        complex_results = service._match_reserved(
            "mata kuliah semester 2 sistem informasi"
        )
        assert complex_results == []

    def test_combine_reserved_and_hybrid_dedup_and_topk(self):
        service = search_module.SearchService.__new__(search_module.SearchService)

        reserved = [
            RelatedPage(
                title="Reserved A",
                tautan="https://a",
                score=1.0,
                labels=["ReservedIntent"],
                snippet="a",
                matched_by="reserved",
            ),
            RelatedPage(
                title="Reserved Dup",
                tautan="https://a",
                score=1.0,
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

        result = service._combine_reserved_and_hybrid(
            reserved=reserved, hybrid=hybrid, top_k=2
        )
        assert len(result) == 2
        assert result[0].tautan == "https://a"
        assert result[1].tautan == "https://b"

    def test_combine_reserved_and_hybrid_returns_early_when_topk_hit(self):
        service = search_module.SearchService.__new__(search_module.SearchService)
        reserved = [
            RelatedPage(
                title="Reserved A",
                tautan="https://a",
                score=1.0,
                labels=["ReservedIntent"],
                snippet="a",
                matched_by="reserved",
            )
        ]
        hybrid = [
            RelatedPage(
                title="Hybrid B",
                tautan="https://b",
                score=0.9,
                labels=["Berita"],
                snippet="b",
                matched_by="vector",
            )
        ]

        result = service._combine_reserved_and_hybrid(
            reserved=reserved, hybrid=hybrid, top_k=1
        )
        assert len(result) == 1
        assert result[0].tautan == "https://a"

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
        normalized = search_module.SearchService._normalize_snippet(
            long_text, max_len=30
        )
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

        merged_no_empty = service._merge_candidates(
            candidates, include_without_tautan=False
        )
        assert len(merged_no_empty) == 1
        assert merged_no_empty[0].tautan == "https://a"
        assert merged_no_empty[0].score == pytest.approx(0.9)
        assert merged_no_empty[0].matched_by == "keyword+vector"

        merged_with_empty = service._merge_candidates(
            candidates, include_without_tautan=True
        )
        assert len(merged_with_empty) == 2

    def test_merge_candidates_uses_best_node_title_and_labels_per_link(self):
        service = search_module.SearchService.__new__(search_module.SearchService)

        candidates = [
            RetrievedNode(
                title="Low Rank Title",
                tautan="https://same-link",
                snippet="low snippet",
                labels=["LowTag", "KeepOut"],
                score=0.4,
                matched_by="keyword",
            ),
            RetrievedNode(
                title="Best Rank Title",
                tautan="https://same-link",
                snippet="best snippet",
                labels=["BestTag"],
                score=0.9,
                matched_by="vector",
            ),
        ]

        merged = service._merge_candidates(candidates, include_without_tautan=False)

        assert len(merged) == 1
        assert merged[0].title == "Best Rank Title"
        assert merged[0].labels == ["BestTag"]
        assert merged[0].matched_by == "keyword+vector"

    def test_advanced_search_orchestration(self, monkeypatch):
        monkeypatch.setenv("SEARCH_RAG_SOURCE", "GRAPH")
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

        monkeypatch.setattr(
            search_module,
            "HuggingFaceEmbeddings",
            MagicMock(return_value=fake_embeddings),
        )
        monkeypatch.setattr(
            search_module, "get_neo4j_connection", MagicMock(return_value=MagicMock())
        )
        monkeypatch.setattr(
            search_module, "Neo4jService", MagicMock(return_value=fake_neo4j_service)
        )
        _patch_intent_files(monkeypatch)

        service = search_module.SearchService()
        response = service.advanced_search(
            "informasi laboratorium", top_k=5, include_without_tautan=False
        )

        assert isinstance(response, AdvancedSearchResponse)
        assert response.total == 1
        assert isinstance(response.raw_total, int)
        assert response.results[0].title == "Beasiswa"

        fake_neo4j_service.vector_search.assert_called_once()
        vector_call = fake_neo4j_service.vector_search.call_args.kwargs
        assert vector_call["top_k_per_index"] == 5

        fake_neo4j_service.keyword_search.assert_called_once_with(
            query_text="informasi laboratorium", limit=20
        )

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

        monkeypatch.setattr(
            search_module,
            "HuggingFaceEmbeddings",
            MagicMock(return_value=fake_embeddings),
        )
        monkeypatch.setattr(
            search_module, "get_neo4j_connection", MagicMock(return_value=MagicMock())
        )
        monkeypatch.setattr(
            search_module, "Neo4jService", MagicMock(return_value=fake_neo4j_service)
        )
        _patch_intent_files(monkeypatch)

        service = search_module.SearchService()
        response = service.advanced_search(
            "sarjana ilmu komputer", top_k=3, include_without_tautan=False
        )

        assert response.total >= 1
        assert (
            response.results[0].tautan == "https://cs.ui.ac.id/sarjana-ilmu-komputer/"
        )
        assert response.results[0].matched_by == "reserved"

    def test_numeric_query_prioritizes_exact_semester_term(self, monkeypatch):
        monkeypatch.setenv("SEARCH_RAG_SOURCE", "GRAPH")
        fake_embeddings = MagicMock()
        fake_embeddings.embed_query.return_value = [0.1, 0.2]

        fake_neo4j_service = MagicMock()
        fake_neo4j_service.vector_search.return_value = [
            RetrievedNode(
                title="Kurikulum Semester 5 Sistem Informasi",
                tautan="https://example.com/si-semester-5",
                snippet="Detail kurikulum semester 5 program studi sarjana sistem informasi",
                labels=["Akademik", "S1"],
                score=0.98,
                matched_by="vector",
            ),
            RetrievedNode(
                title="Kurikulum Semester 1 Sistem Informasi",
                tautan="https://example.com/si-semester-1",
                snippet="Detail kurikulum semester 1 program studi sarjana sistem informasi",
                labels=["Akademik", "S1"],
                score=0.96,
                matched_by="vector",
            ),
            RetrievedNode(
                title="Kurikulum Semester 4 Sistem Informasi",
                tautan="https://example.com/si-semester-4",
                snippet="Detail kurikulum semester 4 program studi sarjana sistem informasi",
                labels=["Akademik", "S1"],
                score=0.94,
                matched_by="vector",
            ),
            RetrievedNode(
                title="Kurikulum Semester 2 Sistem Informasi",
                tautan="https://example.com/si-semester-2",
                snippet="Detail kurikulum semester 2 program studi sarjana sistem informasi",
                labels=["Akademik", "S1"],
                score=0.88,
                matched_by="vector",
            ),
        ]
        fake_neo4j_service.keyword_search.return_value = []

        monkeypatch.setattr(
            search_module,
            "HuggingFaceEmbeddings",
            MagicMock(return_value=fake_embeddings),
        )
        monkeypatch.setattr(
            search_module, "get_neo4j_connection", MagicMock(return_value=MagicMock())
        )
        monkeypatch.setattr(
            search_module, "Neo4jService", MagicMock(return_value=fake_neo4j_service)
        )
        _patch_intent_files(monkeypatch)

        service = search_module.SearchService()
        response = service.advanced_search(
            "Kurikulum Semester 2 Program Studi Sarjana Sistem Informasi", top_k=5
        )

        assert response.total >= 1
        assert response.results[0].tautan == "https://example.com/si-semester-2"

    def test_numeric_query_can_outrank_reserved_without_numeric_context(
        self, monkeypatch
    ):
        monkeypatch.setenv("SEARCH_RAG_SOURCE", "GRAPH")
        fake_embeddings = MagicMock()
        fake_embeddings.embed_query.return_value = [0.1, 0.2]

        fake_neo4j_service = MagicMock()
        fake_neo4j_service.vector_search.return_value = [
            RetrievedNode(
                title="Kurikulum Semester 2 Sistem Informasi",
                tautan="https://example.com/si-semester-2",
                snippet="Rincian semester 2 untuk program studi sarjana sistem informasi",
                labels=["Akademik", "S1"],
                score=0.89,
                matched_by="vector",
            )
        ]
        fake_neo4j_service.keyword_search.return_value = []

        monkeypatch.setattr(
            search_module,
            "HuggingFaceEmbeddings",
            MagicMock(return_value=fake_embeddings),
        )
        monkeypatch.setattr(
            search_module, "get_neo4j_connection", MagicMock(return_value=MagicMock())
        )
        monkeypatch.setattr(
            search_module, "Neo4jService", MagicMock(return_value=fake_neo4j_service)
        )
        _patch_intent_files(monkeypatch)

        service = search_module.SearchService()
        response = service.advanced_search(
            "Kurikulum Semester 2 Program Studi Sarjana Sistem Informasi", top_k=3
        )

        assert response.total >= 1
        assert response.results[0].tautan == "https://example.com/si-semester-2"

    def test_reserved_major_returns_three_tiers_when_topk_three(self, monkeypatch):
        fake_embeddings = MagicMock()
        fake_embeddings.embed_query.return_value = [0.1, 0.2]

        fake_neo4j_service = MagicMock()
        fake_neo4j_service.vector_search.return_value = []
        fake_neo4j_service.keyword_search.return_value = []

        monkeypatch.setattr(
            search_module,
            "HuggingFaceEmbeddings",
            MagicMock(return_value=fake_embeddings),
        )
        monkeypatch.setattr(
            search_module, "get_neo4j_connection", MagicMock(return_value=MagicMock())
        )
        monkeypatch.setattr(
            search_module, "Neo4jService", MagicMock(return_value=fake_neo4j_service)
        )
        _patch_intent_files(monkeypatch)

        service = search_module.SearchService()
        response = service.advanced_search(
            "ilmu komputer", top_k=3, include_without_tautan=False
        )

        assert response.total == 3
        assert [r.tautan for r in response.results] == [
            "https://cs.ui.ac.id/sarjana-ilmu-komputer/",
            "https://cs.ui.ac.id/magister-ilmu-komputer/",
            "https://cs.ui.ac.id/doktor-ilmu-komputer/",
        ]

    def test_regular_search_uses_lexical_only(self, monkeypatch):
        monkeypatch.setenv("SEARCH_RAG_SOURCE", "GRAPH")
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

        monkeypatch.setattr(
            search_module,
            "HuggingFaceEmbeddings",
            MagicMock(return_value=fake_embeddings),
        )
        monkeypatch.setattr(
            search_module, "get_neo4j_connection", MagicMock(return_value=MagicMock())
        )
        monkeypatch.setattr(
            search_module, "Neo4jService", MagicMock(return_value=fake_neo4j_service)
        )
        _patch_intent_files(monkeypatch)

        service = search_module.SearchService()
        response = service.regular_search(
            "layanan", top_k=5, include_without_tautan=False
        )

        assert isinstance(response, RegularSearchResponse)
        assert response.total == 1
        assert isinstance(response.raw_total, int)
        assert response.results[0].title == "Layanan Mahasiswa"

        fake_neo4j_service.keyword_search.assert_called_once_with(
            query_text="layanan", limit=20
        )
        fake_neo4j_service.vector_search.assert_not_called()
        fake_embeddings.embed_query.assert_not_called()

    def test_advanced_search_chunks_mode_routes_to_chunks_methods(self, monkeypatch):
        fake_embeddings = MagicMock()
        fake_embeddings.embed_query.return_value = [0.1, 0.2]

        fake_neo4j_service = MagicMock()
        fake_neo4j_service.vector_search.return_value = []
        fake_neo4j_service.keyword_search.return_value = []
        fake_neo4j_service.vector_search_chunks.return_value = [
            RetrievedNode(
                title="chunk-1",
                tautan="https://chunk-source",
                snippet="chunk text",
                labels=["Semester6"],
                score=0.85,
                matched_by="vector",
            )
        ]
        fake_neo4j_service.keyword_search_chunks.return_value = [
            RetrievedNode(
                title="chunk-1",
                tautan="https://chunk-source",
                snippet="chunk text",
                labels=["Semester6"],
                score=1.8,
                matched_by="keyword",
            )
        ]

        monkeypatch.setenv("SEARCH_RAG_SOURCE", "CHUNKS")
        monkeypatch.setattr(
            search_module,
            "HuggingFaceEmbeddings",
            MagicMock(return_value=fake_embeddings),
        )
        monkeypatch.setattr(
            search_module, "get_neo4j_connection", MagicMock(return_value=MagicMock())
        )
        monkeypatch.setattr(
            search_module, "Neo4jService", MagicMock(return_value=fake_neo4j_service)
        )
        _patch_intent_files(monkeypatch)

        service = search_module.SearchService()
        response = service.advanced_search("semester 6", top_k=5)

        assert response.total == 1
        fake_neo4j_service.vector_search_chunks.assert_called_once()
        # Because we only return 1 item, fallback will be triggered, resulting in 2 calls
        from unittest.mock import call

        fake_neo4j_service.keyword_search_chunks.assert_has_calls(
            [
                call(query_text="+semester +6", limit=20),
                call(query_text="semester 6", limit=20),
            ]
        )
        fake_neo4j_service.vector_search.assert_not_called()
        fake_neo4j_service.keyword_search.assert_not_called()

    def test_execute_adaptive_retrieval_filters_numeric_mismatch_candidates(
        self, monkeypatch
    ):
        monkeypatch.setenv("SEARCH_RAG_SOURCE", "GRAPH")
        fake_embeddings = MagicMock()
        fake_embeddings.embed_query.return_value = [0.1, 0.2]

        fake_neo4j_service = MagicMock()
        fake_neo4j_service.vector_search.return_value = [
            RetrievedNode(
                title="Kurikulum Semester 5",
                tautan="https://example.com/semester-5",
                snippet="Mata kuliah semester 5 sistem informasi",
                labels=["Akademik", "S1"],
                score=0.91,
                matched_by="vector",
            ),
            RetrievedNode(
                title="Kurikulum Semester 2",
                tautan="https://example.com/semester-2",
                snippet="Mata kuliah semester 2 sistem informasi",
                labels=["Akademik", "S1"],
                score=0.87,
                matched_by="vector",
            ),
        ]
        fake_neo4j_service.keyword_search.return_value = []

        monkeypatch.setattr(
            search_module,
            "HuggingFaceEmbeddings",
            MagicMock(return_value=fake_embeddings),
        )
        monkeypatch.setattr(
            search_module, "get_neo4j_connection", MagicMock(return_value=MagicMock())
        )
        monkeypatch.setattr(
            search_module, "Neo4jService", MagicMock(return_value=fake_neo4j_service)
        )
        _patch_intent_files(monkeypatch)

        service = search_module.SearchService()
        vector_results, keyword_results = service._execute_adaptive_retrieval(
            "mata kuliah semester 2 sistem informasi",
            top_k=20,
        )

        assert keyword_results == []
        assert len(vector_results) == 1
        assert vector_results[0].tautan == "https://example.com/semester-2"

    def test_regular_search_chunks_mode_normalizes_keyword_scores(self, monkeypatch):
        fake_embeddings = MagicMock()
        fake_neo4j_service = MagicMock()
        fake_neo4j_service.vector_search.return_value = []
        fake_neo4j_service.keyword_search.return_value = []
        fake_neo4j_service.keyword_search_chunks.return_value = [
            RetrievedNode(
                title="chunk-high",
                tautan="https://chunk-high",
                snippet="high",
                labels=["Tag"],
                score=3.0,
                matched_by="keyword",
            ),
            RetrievedNode(
                title="chunk-low",
                tautan="https://chunk-low",
                snippet="low",
                labels=["Tag"],
                score=1.0,
                matched_by="keyword",
            ),
        ]

        monkeypatch.setenv("SEARCH_RAG_SOURCE", "CHUNKS")
        monkeypatch.setattr(
            search_module,
            "HuggingFaceEmbeddings",
            MagicMock(return_value=fake_embeddings),
        )
        monkeypatch.setattr(
            search_module, "get_neo4j_connection", MagicMock(return_value=MagicMock())
        )
        monkeypatch.setattr(
            search_module, "Neo4jService", MagicMock(return_value=fake_neo4j_service)
        )
        _patch_intent_files(monkeypatch)

        service = search_module.SearchService()
        response = service.regular_search("topik umum", top_k=5)

        fake_neo4j_service.keyword_search_chunks.assert_called_once_with(
            query_text="topik umum", limit=20
        )
        fake_neo4j_service.keyword_search.assert_not_called()

        assert response.total == 2
        assert response.results[0].score == pytest.approx(0.75)
        assert response.results[1].score == pytest.approx(0.5)

    def test_normalize_chunk_score_bounded(self):
        service = search_module.SearchService.__new__(search_module.SearchService)
        assert service._normalize_chunk_score(-1.0) == pytest.approx(0.0)
        assert service._normalize_chunk_score(0.0) == pytest.approx(0.0)
        assert service._normalize_chunk_score(1.0) == pytest.approx(0.5)

    def test_get_search_service_singleton(self, monkeypatch):
        monkeypatch.setattr(search_module, "_search_service", None)
        monkeypatch.setattr(
            search_module,
            "SearchService",
            MagicMock(side_effect=[MagicMock(), MagicMock()]),
        )

        first = search_module.get_search_service()
        second = search_module.get_search_service()

        assert first is second
        assert search_module.SearchService.call_count == 1

    def test_normalize_filter_values_handles_empty_and_source_url(self):
        normalized = search_module.SearchService._normalize_filter_values(
            labels=[" Beasiswa ", "", "   ", "Akademik"],
            matched_by=" Keyword+Vector ",
            min_score=0.7,
            has_tautan=True,
            jenjang=" S1 ",
            source="https://CS.UI.AC.ID/path",
        )

        assert normalized["labels"] == ["Beasiswa", "Akademik"]
        assert normalized["matched_by"] == "hybrid"
        assert normalized["min_score"] == pytest.approx(0.7)
        assert normalized["has_tautan"] is True
        assert normalized["jenjang"] == "s1"
        assert normalized["source"] == "cs.ui.ac.id"

    def test_normalize_filter_values_skips_non_string_labels(self):
        normalized = search_module.SearchService._normalize_filter_values(
            labels=["Beasiswa", 123, " Akademik "],
            matched_by=None,
            min_score=None,
            has_tautan=None,
            jenjang=None,
            source=None,
        )
        assert normalized["labels"] == ["Beasiswa", "Akademik"]

    def test_parse_filters_maps_jenjang_label_variants(self):
        filters = search_module.SearchService._parse_filters(
            labels=["S1", "Akademik"],
            matched_by="vector",
            min_score=0.5,
            has_tautan=None,
            jenjang="sarjana",
            source="cs.ui.ac.id",
        )

        assert filters.labels == {"S1", "Akademik"}
        assert filters.matched_by == "vector"
        assert filters.min_score == pytest.approx(0.5)
        assert filters.has_tautan is None
        assert filters.jenjang_labels == {"S1", "Sarjana"}
        assert filters.source_host == "cs.ui.ac.id"


class TestAdvancedSearchFilters:
    """Memastikan advanced_search menerapkan semua filter MVP dengan benar."""

    def test_filter_labels_single_match(self, monkeypatch):
        response = _run_search(
            monkeypatch,
            query="info",
            top_k=5,
            labels=["Beasiswa"],
            vector_specs=[
                {
                    "title": "Beasiswa A",
                    "tautan": "https://a",
                    "labels": ["Beasiswa"],
                    "score": 0.9,
                },
                {
                    "title": "Berita B",
                    "tautan": "https://b",
                    "labels": ["Berita"],
                    "score": 0.8,
                },
            ],
        )
        tautans = [r.tautan for r in response.results]
        assert "https://a" in tautans
        assert "https://b" not in tautans

    def test_filter_labels_multiple(self, monkeypatch):
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://a", labels=["Beasiswa"], score=0.9),
                _node(tautan="https://b", labels=["Akademik"], score=0.8),
                _node(tautan="https://c", labels=["Berita"], score=0.7),
            ],
        )
        response = service.advanced_search(
            "x", top_k=5, labels=["Beasiswa", "Akademik"]
        )
        tautans = [r.tautan for r in response.results]
        assert "https://a" in tautans
        assert "https://b" in tautans
        assert "https://c" not in tautans

    def test_filter_labels_no_match_returns_empty(self, monkeypatch):
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://a", labels=["Berita"], score=0.9),
            ],
        )
        response = service.advanced_search("x", top_k=5, labels=["Beasiswa"])
        assert response.total == 0
        assert response.results == []

    def test_filter_matched_by_vector_only(self, monkeypatch):
        response = _run_search(
            monkeypatch,
            top_k=5,
            matched_by="vector",
            vector_specs=[
                {"tautan": "https://vec", "matched_by": "vector", "score": 0.9},
            ],
            keyword_specs=[
                {"tautan": "https://kw", "matched_by": "keyword", "score": 0.8},
            ],
        )
        tautans = [r.tautan for r in response.results]
        assert "https://vec" in tautans
        assert "https://kw" not in tautans

    def test_filter_matched_by_keyword_only(self, monkeypatch):
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://vec", matched_by="vector", score=0.9),
            ],
            keyword_results=[
                _node(tautan="https://kw", matched_by="keyword", score=0.8),
            ],
        )
        response = service.advanced_search("x", top_k=5, matched_by="keyword")
        tautans = [r.tautan for r in response.results]
        assert "https://kw" in tautans
        assert "https://vec" not in tautans

    def test_filter_matched_by_hybrid_includes_both(self, monkeypatch):
        """matched_by='hybrid' → node yang muncul di kedua index lolos."""
        # Node dengan tautan sama dari dua sumber → merged matched_by = "keyword+vector"
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://shared", matched_by="vector", score=0.9),
                _node(tautan="https://veconly", matched_by="vector", score=0.7),
            ],
            keyword_results=[
                _node(tautan="https://shared", matched_by="keyword", score=0.6),
            ],
        )
        response = service.advanced_search("x", top_k=5, matched_by="hybrid")
        tautans = [r.tautan for r in response.results]
        assert "https://shared" in tautans
        assert "https://veconly" not in tautans

    def test_filter_matched_by_no_match_returns_empty(self, monkeypatch):
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://vec", matched_by="vector", score=0.9)
            ],
            keyword_results=[],
        )
        response = service.advanced_search("x", top_k=5, matched_by="keyword")
        assert response.total == 0

    def test_filter_min_score_basic(self, monkeypatch):
        response = _run_search(
            monkeypatch,
            top_k=5,
            min_score=0.7,
            vector_specs=[
                {"tautan": "https://high", "score": 0.9},
                {"tautan": "https://low", "score": 0.4},
            ],
        )
        tautans = [r.tautan for r in response.results]
        assert "https://high" in tautans
        assert "https://low" not in tautans

    def test_filter_min_score_boundary_inclusive(self, monkeypatch):
        """Node dengan score == min_score harus lolos."""
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://exact", score=0.75),
                _node(tautan="https://below", score=0.74),
            ],
        )
        response = service.advanced_search("x", top_k=5, min_score=0.75)
        tautans = [r.tautan for r in response.results]
        assert "https://exact" in tautans
        assert "https://below" not in tautans

    def test_filter_min_score_very_high_returns_empty(self, monkeypatch):
        """min_score=1.0 dengan semua node < 1.0 → hasil kosong."""
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://a", score=0.99),
                _node(tautan="https://b", score=0.85),
            ],
        )
        response = service.advanced_search("x", top_k=5, min_score=1.0)
        assert response.total == 0

    def test_filter_min_score_zero_returns_all(self, monkeypatch):
        """min_score=0.0 tidak membuang hasil apa pun."""
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://a", score=0.9),
                _node(tautan="https://b", score=0.7),
            ],
        )
        response = service.advanced_search("x", top_k=5, min_score=0.0)
        assert response.total == 2

    def test_filter_has_tautan_true(self, monkeypatch):
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://a", score=0.9),
                _node(tautan="", score=0.8),
            ],
        )
        response = service.advanced_search(
            "x", top_k=5, include_without_tautan=True, has_tautan=True
        )
        tautans = [r.tautan for r in response.results]
        assert "https://a" in tautans
        assert "" not in tautans

    def test_filter_has_tautan_false(self, monkeypatch):
        """has_tautan=False → hanya node tanpa tautan yang lolos."""
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://a", score=0.9),
                _node(tautan="", score=0.8),
            ],
        )
        response = service.advanced_search(
            "x", top_k=5, include_without_tautan=True, has_tautan=False
        )
        tautans = [r.tautan for r in response.results]
        assert "" in tautans
        assert "https://a" not in tautans

    def test_filter_has_tautan_none_uses_include_without_tautan(self, monkeypatch):
        """has_tautan=None → perilaku default mengikuti include_without_tautan."""
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://a", score=0.9),
                _node(tautan="", score=0.8),
            ],
        )
        # node tanpa tautan dibuang
        resp_exclude = service.advanced_search(
            "x", top_k=5, include_without_tautan=False, has_tautan=None
        )
        assert all(r.tautan for r in resp_exclude.results)

        # node tanpa tautan masuk
        resp_include = service.advanced_search(
            "x", top_k=5, include_without_tautan=True, has_tautan=None
        )
        assert any(r.tautan == "" for r in resp_include.results)

    def test_filter_jenjang_s1(self, monkeypatch):
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://a", labels=["S1", "Akademik"], score=0.9),
                _node(tautan="https://b", labels=["S2", "Akademik"], score=0.8),
                _node(tautan="https://c", labels=["Berita"], score=0.7),
            ],
        )
        response = service.advanced_search("x", top_k=5, jenjang="S1")
        tautans = [r.tautan for r in response.results]
        assert "https://a" in tautans
        assert "https://b" not in tautans
        assert "https://c" not in tautans

    def test_filter_jenjang_no_match_returns_empty(self, monkeypatch):
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://a", labels=["S1"], score=0.9),
            ],
        )
        response = service.advanced_search("x", top_k=5, jenjang="D3")
        assert response.total == 0

    def test_filter_source_match(self, monkeypatch):
        response = _run_search(
            monkeypatch,
            top_k=5,
            source="cs.ui.ac.id",
            vector_specs=[
                {"tautan": "https://cs.ui.ac.id/info", "score": 0.9},
                {"tautan": "https://other.com/info", "score": 0.8},
            ],
        )
        tautans = [r.tautan for r in response.results]
        assert "https://cs.ui.ac.id/info" in tautans
        assert "https://other.com/info" not in tautans

    def test_filter_source_no_match_returns_empty(self, monkeypatch):
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://other.com/info", score=0.9),
            ],
        )
        response = service.advanced_search("x", top_k=5, source="cs.ui.ac.id")
        assert response.total == 0

    def test_filter_source_partial_domain_not_matched(self, monkeypatch):
        """'ui.ac.id' tidak boleh mencocokkan 'notui.ac.id'."""
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://notui.ac.id/page", score=0.9),
                _node(tautan="https://cs.ui.ac.id/page", score=0.8),
            ],
        )
        response = service.advanced_search("x", top_k=5, source="ui.ac.id")
        tautans = [r.tautan for r in response.results]
        assert "https://cs.ui.ac.id/page" in tautans

    def test_filter_source_ignores_pages_without_tautan(self):
        service = search_module.SearchService.__new__(search_module.SearchService)
        pages = [
            RelatedPage(
                title="No Link",
                tautan=None,
                score=0.9,
                labels=["Berita"],
                snippet="x",
                matched_by="vector",
            )
        ]
        filters = search_module.SearchFilters(
            labels=None,
            matched_by=None,
            min_score=None,
            has_tautan=None,
            jenjang_labels=None,
            source_host="cs.ui.ac.id",
        )
        assert service._apply_filters(pages, filters) == []

    def test_filter_source_invalid_url_parsing_is_handled(self, monkeypatch):
        service = search_module.SearchService.__new__(search_module.SearchService)
        page = RelatedPage(
            title="Bad URL",
            tautan="https://cs.ui.ac.id/path",
            score=0.9,
            labels=["Berita"],
            snippet="x",
            matched_by="vector",
        )
        filters = search_module.SearchFilters(
            labels=None,
            matched_by=None,
            min_score=None,
            has_tautan=None,
            jenjang_labels=None,
            source_host="cs.ui.ac.id",
        )
        monkeypatch.setattr(
            search_module,
            "urlparse",
            lambda *_: (_ for _ in ()).throw(ValueError("bad")),
        )
        assert service._apply_filters([page], filters) == []

    def test_filter_labels_and_min_score_combined(self, monkeypatch):
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://a", labels=["Beasiswa"], score=0.9),  # lolos
                _node(
                    tautan="https://b", labels=["Beasiswa"], score=0.5
                ),  # score terlalu rendah
                _node(
                    tautan="https://c", labels=["Berita"], score=0.95
                ),  # label tidak cocok
            ],
        )
        response = service.advanced_search(
            "x", top_k=5, labels=["Beasiswa"], min_score=0.7
        )
        tautans = [r.tautan for r in response.results]
        assert tautans == ["https://a"]

    def test_filter_source_and_min_score_combined(self, monkeypatch):
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://cs.ui.ac.id/a", score=0.9),  # lolos
                _node(tautan="https://cs.ui.ac.id/b", score=0.4),  # score rendah
                _node(tautan="https://other.com/c", score=0.95),  # domain salah
            ],
        )
        response = service.advanced_search(
            "x", top_k=5, source="cs.ui.ac.id", min_score=0.7
        )
        tautans = [r.tautan for r in response.results]
        assert "https://cs.ui.ac.id/a" in tautans
        assert "https://cs.ui.ac.id/b" not in tautans
        assert "https://other.com/c" not in tautans

    def test_filter_all_filters_combined_single_match(self, monkeypatch):
        """Semua filter aktif sekaligus — hanya satu node yang memenuhi semua kriteria."""
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                # Satu-satunya yang lolos semua filter
                _node(
                    tautan="https://cs.ui.ac.id/beasiswa",
                    labels=["Beasiswa", "S1"],
                    score=0.88,
                    matched_by="vector",
                ),
                # Gagal min_score
                _node(
                    tautan="https://cs.ui.ac.id/lain",
                    labels=["Beasiswa", "S1"],
                    score=0.60,
                    matched_by="vector",
                ),
                # Gagal source
                _node(
                    tautan="https://other.com/beasiswa",
                    labels=["Beasiswa", "S1"],
                    score=0.90,
                    matched_by="vector",
                ),
                # Gagal label
                _node(
                    tautan="https://cs.ui.ac.id/berita",
                    labels=["Berita"],
                    score=0.90,
                    matched_by="vector",
                ),
            ],
        )
        response = service.advanced_search(
            "beasiswa",
            top_k=5,
            labels=["Beasiswa"],
            min_score=0.75,
            source="cs.ui.ac.id",
            jenjang="S1",
            matched_by="vector",
            has_tautan=True,
        )
        assert response.total == 1
        assert response.results[0].tautan == "https://cs.ui.ac.id/beasiswa"

    def test_conflicting_filters_has_tautan_true_and_include_without_tautan_false(
        self, monkeypatch
    ):
        """
        has_tautan=True dan include_without_tautan=False → sama-sama membuang
        node tanpa tautan; tidak ada konflik, hasilnya konsisten.
        """
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://a", score=0.9),
                _node(tautan="", score=0.8),
            ],
        )
        response = service.advanced_search(
            "x", top_k=5, include_without_tautan=False, has_tautan=True
        )
        assert all(r.tautan for r in response.results)

    def test_conflicting_labels_and_matched_by_no_overlap(self, monkeypatch):
        """
        labels=['Beasiswa'] tapi semua node Beasiswa datang dari 'keyword',
        sementara matched_by='vector' → hasil kosong.
        """
        service, _ = _make_service(
            monkeypatch,
            keyword_results=[
                _node(
                    tautan="https://kw",
                    labels=["Beasiswa"],
                    score=0.9,
                    matched_by="keyword",
                ),
            ],
            vector_results=[
                _node(
                    tautan="https://vec",
                    labels=["Berita"],
                    score=0.8,
                    matched_by="vector",
                ),
            ],
        )
        response = service.advanced_search(
            "x", top_k=5, labels=["Beasiswa"], matched_by="vector"
        )
        assert response.total == 0

    def test_min_score_above_all_candidates_empty(self, monkeypatch):
        """min_score lebih tinggi dari semua node → hasil selalu kosong."""
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://a", score=0.99),
                _node(tautan="https://b", score=0.95),
                _node(tautan="https://c", score=0.80),
            ],
        )
        response = service.advanced_search("x", top_k=5, min_score=1.0)
        assert response.total == 0
        assert response.results == []

    def test_topk_applied_before_limit_in_advanced_search(self, monkeypatch):
        """advanced_search membatasi top_k dulu, lalu page/limit memotong window dari top_k tersebut."""
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan=f"https://page{i}.com", score=round(0.9 - i * 0.05, 2))
                for i in range(10)
            ],
        )
        response = service.advanced_search("x", top_k=3, page=1, limit=10)
        assert response.total == 3
        assert len(response.results) == 3

    def test_all_filters_none_returns_unfiltered(self, monkeypatch):
        """Semua filter None → tidak ada yang dibuang (hanya top_k yang membatasi)."""
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://a", labels=["Beasiswa"], score=0.9),
                _node(tautan="https://b", labels=["Berita"], score=0.7),
            ],
        )
        response = service.advanced_search(
            "x",
            top_k=10,
            labels=None,
            matched_by=None,
            min_score=None,
            has_tautan=None,
            jenjang=None,
            source=None,
        )
        assert response.total == 2

    def test_empty_vector_and_keyword_results(self, monkeypatch):
        """Kedua index mengembalikan kosong → response total 0."""
        service, _ = _make_service(monkeypatch, vector_results=[], keyword_results=[])
        response = service.advanced_search("apapun", top_k=5, min_score=0.5)
        assert response.total == 0
        assert response.results == []

    def test_regular_search_reserved_branch_combines_and_limits(self, monkeypatch):
        service, _ = _make_service(
            monkeypatch,
            keyword_results=[
                _node(tautan="https://other.com/1", matched_by="keyword", score=0.6),
                _node(tautan="https://other.com/2", matched_by="keyword", score=0.5),
            ],
        )

        response = service.regular_search("beasiswa", top_k=1)
        assert response.total == 1
        assert response.results[0].matched_by == "reserved"


class TestAdvancedSearchPagination:
    """Memastikan pagination diterapkan setelah filtering, bukan sebelumnya."""

    def test_pagination_default_page1_returns_first_window(self, monkeypatch):
        """page=1, limit=3 → hanya 3 hasil pertama."""
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan=f"https://page{i}.com", score=round(0.9 - i * 0.05, 2))
                for i in range(6)
            ],
        )
        response = service.advanced_search("x", top_k=10, page=1, limit=3)
        assert response.total == 3
        assert response.results[0].tautan == "https://page0.com"
        assert response.results[-1].tautan == "https://page2.com"

    def test_pagination_page2_returns_second_window(self, monkeypatch):
        """page=2, limit=3 → hasil index 3–5."""
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan=f"https://page{i}.com", score=round(0.9 - i * 0.05, 2))
                for i in range(6)
            ],
        )
        response = service.advanced_search("x", top_k=10, page=2, limit=3)
        assert response.total == 3
        assert response.results[0].tautan == "https://page3.com"
        assert response.results[-1].tautan == "https://page5.com"

    def test_pagination_last_page_partial_window(self, monkeypatch):
        """5 kandidat, limit=3 → page 2 hanya dapat 2 hasil."""
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan=f"https://page{i}.com", score=round(0.9 - i * 0.05, 2))
                for i in range(5)
            ],
        )
        response = service.advanced_search("x", top_k=10, page=2, limit=3)
        assert response.total == 2
        assert response.results[0].tautan == "https://page3.com"
        assert response.results[-1].tautan == "https://page4.com"

    def test_pagination_page_beyond_data_returns_empty(self, monkeypatch):
        """page jauh melebihi jumlah data → results kosong."""
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan=f"https://page{i}.com", score=round(0.9 - i * 0.05, 2))
                for i in range(3)
            ],
        )
        response = service.advanced_search("x", top_k=10, page=99, limit=10)
        assert response.total == 0
        assert response.results == []

    def test_pagination_page1_exact_fit(self, monkeypatch):
        """Jumlah hasil == limit → page 1 penuh, page 2 kosong."""
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan=f"https://page{i}.com", score=round(0.9 - i * 0.05, 2))
                for i in range(3)
            ],
        )
        response_p1 = service.advanced_search("x", top_k=10, page=1, limit=3)
        assert response_p1.total == 3

        response_p2 = service.advanced_search("x", top_k=10, page=2, limit=3)
        assert response_p2.total == 0
        assert response_p2.results == []

    def test_paginate_results_helper_basic_window(self):
        service = search_module.SearchService.__new__(search_module.SearchService)
        pages = [
            RelatedPage(
                title=f"P{i}",
                tautan=f"https://p{i}.com",
                score=0.9,
                labels=["Berita"],
                snippet="s",
                matched_by="vector",
            )
            for i in range(6)
        ]

        page_2 = service._paginate_results(pages, page=2, limit=2)
        assert [item.tautan for item in page_2] == ["https://p2.com", "https://p3.com"]

    def test_topk_and_page_limit_semantics_combination(self, monkeypatch):
        """top_k membatasi kandidat final dulu; page/limit bekerja di atas window top_k."""
        service, fake_neo4j = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan=f"https://page{i}.com", score=round(0.9 - i * 0.02, 2))
                for i in range(8)
            ],
            keyword_results=[],
        )

        response = service.advanced_search("x", top_k=3, page=2, limit=3)
        assert response.total == 0
        assert response.results == []

        vector_call = fake_neo4j.vector_search.call_args.kwargs
        assert vector_call["top_k_per_index"] == 3
        fake_neo4j.keyword_search.assert_called_once_with(query_text="x", limit=12)

    def test_filter_applied_before_pagination(self, monkeypatch):
        """
        Filter (min_score) harus dijalankan dulu sebelum pagination.
        Dari 6 kandidat, hanya 3 yang lolos filter → page=1&limit=2 dapat 2,
        page=2&limit=2 dapat 1, bukan sisa dari 6 kandidat mentah.
        """
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://high0.com", score=0.95),
                _node(tautan="https://low0.com", score=0.40),  # terbuang
                _node(tautan="https://high1.com", score=0.88),
                _node(tautan="https://low1.com", score=0.30),  # terbuang
                _node(tautan="https://high2.com", score=0.80),
                _node(tautan="https://low2.com", score=0.20),  # terbuang
            ],
        )
        response_p1 = service.advanced_search(
            "x", top_k=10, min_score=0.75, page=1, limit=2
        )
        assert response_p1.total == 2
        tautans_p1 = [r.tautan for r in response_p1.results]
        assert "https://low0.com" not in tautans_p1
        assert "https://low1.com" not in tautans_p1

        response_p2 = service.advanced_search(
            "x", top_k=10, min_score=0.75, page=2, limit=2
        )
        assert response_p2.total == 1
        assert response_p2.results[0].tautan == "https://high2.com"

    def test_labels_filter_then_paginate(self, monkeypatch):
        """Labels filter diterapkan dulu, baru dipaginasi."""
        service, _ = _make_service(
            monkeypatch,
            vector_results=[
                _node(tautan="https://a", labels=["Beasiswa"], score=0.9),
                _node(tautan="https://b", labels=["Berita"], score=0.85),  # terbuang
                _node(tautan="https://c", labels=["Beasiswa"], score=0.8),
                _node(tautan="https://d", labels=["Berita"], score=0.75),  # terbuang
                _node(tautan="https://e", labels=["Beasiswa"], score=0.7),
            ],
        )
        response_p1 = service.advanced_search(
            "x", top_k=10, labels=["Beasiswa"], page=1, limit=2
        )
        assert response_p1.total == 2
        tautans = [r.tautan for r in response_p1.results]
        assert "https://b" not in tautans
        assert "https://d" not in tautans

        response_p2 = service.advanced_search(
            "x", top_k=10, labels=["Beasiswa"], page=2, limit=2
        )
        assert response_p2.total == 1
        assert response_p2.results[0].tautan == "https://e"

    def test_pagination_single_result_page1(self, monkeypatch):
        """Hanya 1 kandidat → page=1&limit=10 dapat 1, page=2 kosong."""
        service, _ = _make_service(
            monkeypatch,
            vector_results=[_node(tautan="https://single.com", score=0.9)],
        )
        response = service.advanced_search("x", top_k=10, page=1, limit=10)
        assert response.total == 1

        response_p2 = service.advanced_search("x", top_k=10, page=2, limit=10)
        assert response_p2.total == 0

    def test_pagination_with_empty_results_after_filter(self, monkeypatch):
        """Filter membuang semua kandidat → semua page mengembalikan kosong."""
        service, _ = _make_service(
            monkeypatch,
            vector_results=[_node(tautan="https://a", score=0.3)],
        )
        for page in (1, 2, 3):
            response = service.advanced_search(
                "x", top_k=10, min_score=0.9, page=page, limit=5
            )
            assert response.total == 0
            assert response.results == []


class TestSearchRobustnessWeirdInputs:
    """Test robustness terhadap input tidak normal."""

    def test_advanced_search_special_characters_only(self, monkeypatch):
        service, _ = _make_service(monkeypatch)

        response = service.advanced_search(
            "%%%###@@@!!!",
            top_k=5,
            include_without_tautan=True,
        )

        assert isinstance(response, AdvancedSearchResponse)
        assert isinstance(response.results, list)
        assert response.total >= 0

    def test_advanced_search_injection_like_input(self, monkeypatch):
        service, fake_neo4j = _make_service(
            monkeypatch,
            vector_results=[
                _node(
                    tautan="https://cs.ui.ac.id/safe",
                    labels=["Berita"],
                    score=0.9,
                    matched_by="vector",
                )
            ],
            keyword_results=[],
        )

        query = '" MATCH (n) DETACH DELETE n //'
        response = service.advanced_search(
            query,
            top_k=5,
            include_without_tautan=True,
        )

        assert isinstance(response, AdvancedSearchResponse)
        assert isinstance(response.results, list)

        # Because this query is long (> 3 words), it's routed to HYBRID now.
        # Since vector returns 1 item, it will also still do KEYWORD search.
        fake_neo4j.vector_search.assert_called_once()
        fake_neo4j.keyword_search.assert_called_once()

    def test_advanced_search_long_input_no_crash(self, monkeypatch):
        service, fake_neo4j = _make_service(monkeypatch)

        long_query = "abc123--" * 20000
        response = service.advanced_search(
            long_query,
            top_k=5,
            include_without_tautan=True,
        )

        assert isinstance(response, AdvancedSearchResponse)
        assert isinstance(response.results, list)
        fake_neo4j.keyword_search.assert_called_once_with(
            query_text=long_query,
            limit=20,
        )

    def test_advanced_search_unicode_and_emoji_input(self, monkeypatch):
        service, _ = _make_service(monkeypatch)

        response = service.advanced_search(
            "🔥 beasiswa 🎓 sistem informasi something 中文 something العربية",
            top_k=5,
            include_without_tautan=True,
        )

        assert isinstance(response, AdvancedSearchResponse)
        assert isinstance(response.results, list)
        assert response.total >= 0

    def test_advanced_search_control_whitespace_input(self, monkeypatch):
        service, _ = _make_service(monkeypatch)

        response = service.advanced_search(
            "\n\t  beasiswa \r\n\t ",
            top_k=5,
            include_without_tautan=True,
        )

        assert isinstance(response, AdvancedSearchResponse)
        assert isinstance(response.results, list)

    def test_regular_search_special_characters_only(self, monkeypatch):
        service, fake_neo4j = _make_service(monkeypatch)

        query = "<<<>>>[]{}|||\\\\"
        response = service.regular_search(
            query,
            top_k=5,
            include_without_tautan=True,
        )

        assert isinstance(response, RegularSearchResponse)
        assert isinstance(response.results, list)
        fake_neo4j.keyword_search.assert_called_once_with(query_text=query, limit=20)

    def test_regular_search_long_input_no_crash(self, monkeypatch):
        service, fake_neo4j = _make_service(monkeypatch)

        long_query = "searchterm" * 3000
        response = service.regular_search(
            long_query,
            top_k=5,
            include_without_tautan=True,
        )

        assert isinstance(response, RegularSearchResponse)
        assert isinstance(response.results, list)
        fake_neo4j.keyword_search.assert_called_once_with(
            query_text=long_query,
            limit=20,
        )

    def test_normalize_text_handles_special_symbols(self):
        normalized = search_module.SearchService._normalize_text(
            "  %%%Beasiswa!!!@@@ S1??? ### "
        )
        assert isinstance(normalized, str)
        assert "beasiswa" in normalized
        assert "s1" in normalized

    def test_contains_phrase_or_typo_with_symbol_noise(self):
        svc = search_module.SearchService
        normalized_query = svc._normalize_text("%%% ilmu ### komputer !!!")
        normalized_phrase = svc._normalize_text("ilmu komputer")

        assert (
            svc._contains_phrase_or_typo(
                normalized_query,
                normalized_phrase,
            )
            is True
        )

    def test_match_reserved_with_symbol_noise(self):
        service = search_module.SearchService.__new__(search_module.SearchService)
        service._reserved_data = RESERVED_FIXTURE
        service._common_aliases = COMMON_FIXTURE

        results = service._match_reserved("!!! beasiswa ???")
        assert isinstance(results, list)
        assert len(results) == 1
        assert results[0].tautan == "https://cs.ui.ac.id/beasiswa/"

    def test_match_reserved_with_very_long_input(self):
        service = search_module.SearchService.__new__(search_module.SearchService)
        service._reserved_data = RESERVED_FIXTURE
        service._common_aliases = COMMON_FIXTURE

        long_query = ("ilmu komputer " * 1000).strip()
        results = service._match_reserved(long_query)

        assert isinstance(results, list)

    def test_source_filter_with_malformed_tautan_does_not_crash(self):
        service = search_module.SearchService.__new__(search_module.SearchService)
        pages = [
            RelatedPage(
                title="Malformed URL",
                tautan="http://[invalid-url",
                score=0.8,
                labels=["Berita"],
                snippet="snippet",
                matched_by="vector",
            )
        ]
        filters = search_module.SearchFilters(
            labels=None,
            matched_by=None,
            min_score=None,
            has_tautan=None,
            jenjang_labels=None,
            source_host="cs.ui.ac.id",
        )

        result = service._apply_filters(pages, filters)
        assert result == []


class TestSearchModuleHelperCoverage:
    def test_search_service_wrapper_delegations_are_exercised(self):
        service = search_module.SearchService.__new__(search_module.SearchService)
        service._common_aliases = {"ilmu komputer": ["ik"]}

        matched_jenjang = service._get_matched_jenjang("informasi sarjana")
        assert "sarjana" in matched_jenjang

        jurusan = {
            "sarjana": {"ilmu komputer": "https://cs.ui.ac.id/sarjana-ilmu-komputer/"}
        }
        matched_majors = service._get_matched_majors("ik", jurusan)
        assert matched_majors == ["ilmu komputer"]

        direct_results: list[RelatedPage] = []
        direct_used_urls: set[str] = set()
        service._push_reserved_jurusan_result(
            results=direct_results,
            used_urls=direct_used_urls,
            jenjang_key="sarjana",
            major_key="ilmu komputer",
            url="https://cs.ui.ac.id/sarjana-ilmu-komputer/",
            score=0.95,
        )
        assert len(direct_results) == 1

        append_major_results: list[RelatedPage] = []
        service._append_major_reserved_results(
            jurusan=jurusan,
            matched_majors=["ilmu komputer"],
            matched_jenjang=["sarjana"],
            results=append_major_results,
            used_urls=set(),
        )
        assert len(append_major_results) == 1

        append_jenjang_results: list[RelatedPage] = []
        service._append_jenjang_reserved_results(
            jurusan=jurusan,
            matched_jenjang=["sarjana"],
            results=append_jenjang_results,
            used_urls=set(),
        )
        assert len(append_jenjang_results) == 1

    def test_search_service_normalize_wrapper_methods(self):
        assert search_module.SearchService._normalize_labels_input(
            [" A ", 123, ""]
        ) == ["A"]
        assert (
            search_module.SearchService._normalize_matched_by_input("keyword+vector")
            == "hybrid"
        )
        assert (
            search_module.SearchService._normalize_source_input("cs.ui.ac.id")
            == "cs.ui.ac.id"
        )

    def test_filter_helper_apply_filters_and_source_helpers(self):
        passing_page = RelatedPage(
            title="Pass",
            tautan="https://cs.ui.ac.id/info",
            score=0.9,
            labels=["Beasiswa", "S1"],
            snippet="x",
            matched_by="keyword+vector",
        )
        failing_page = RelatedPage(
            title="Fail",
            tautan="https://other.com/info",
            score=0.5,
            labels=["Berita"],
            snippet="y",
            matched_by="vector",
        )
        filters = search_module.SearchFilters(
            labels={"Beasiswa"},
            matched_by="hybrid",
            min_score=0.7,
            has_tautan=True,
            jenjang_labels={"S1"},
            source_host="cs.ui.ac.id",
        )

        filtered = search_module.SearchFilterHelper.apply_filters(
            [passing_page, failing_page], filters
        )
        assert filtered == [passing_page]

        assert search_module.SearchFilterHelper.filter_by_source_host(
            [passing_page], None
        ) == [passing_page]
        assert search_module.SearchFilterHelper.filter_by_source_host(
            [passing_page, failing_page], "cs.ui.ac.id"
        ) == [passing_page]

    def test_filter_helper_matches_source_host_edge_cases(self):
        no_link_page = RelatedPage(
            title="No Link",
            tautan=None,
            score=0.7,
            labels=["Berita"],
            snippet="x",
            matched_by="vector",
        )
        malformed_page = RelatedPage(
            title="Malformed",
            tautan="http://[invalid-url",
            score=0.8,
            labels=["Berita"],
            snippet="x",
            matched_by="vector",
        )

        assert (
            search_module.SearchFilterHelper.matches_source_host(
                no_link_page, "cs.ui.ac.id"
            )
            is False
        )
        assert (
            search_module.SearchFilterHelper.matches_source_host(
                malformed_page, "cs.ui.ac.id"
            )
            is False
        )

    def test_normalize_helper_source_empty_candidate(self):
        assert search_module.SearchNormalizeHelper.normalize_source_input("   ") is None
