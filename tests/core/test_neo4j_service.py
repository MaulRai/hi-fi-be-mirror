# ruff: noqa: E501
from unittest.mock import MagicMock

import pytest

from core.services.neo4j_service import (
    VECTOR_INDEXES,
    Neo4jService,
)


def _make_row(
    title="Judul",
    tautan="https://example.com",
    snippet="contoh",
    labels=None,
    score=0.88,
):
    return {
        "title": title,
        "tautan": tautan,
        "snippet": snippet,
        "labels": labels or ["Berita"],
        "score": score,
    }


def _make_service(rows=None):
    connection = MagicMock()
    connection.run_query.return_value = rows if rows is not None else [_make_row()]
    return Neo4jService(connection), connection


class TestNeo4jService:
    def test_vector_search_queries_all_indexes(self):
        service, connection = _make_service()
        results = service.vector_search([0.1, 0.2], top_k_per_index=2)

        assert len(results) == len(VECTOR_INDEXES)
        assert all(item.matched_by == "vector" for item in results)
        assert connection.run_query.call_count == len(VECTOR_INDEXES)

        first_call_kwargs = connection.run_query.call_args_list[0].args[1]
        assert first_call_kwargs["index_name"] == VECTOR_INDEXES[0]
        assert first_call_kwargs["top_k"] == 2
        assert first_call_kwargs["embedding"] == [0.1, 0.2]

    def test_keyword_search_maps_rows(self):
        service, connection = _make_service(
            rows=[
                {
                    "title": "Layanan",
                    "tautan": "",
                    "snippet": "layanan mahasiswa",
                    "labels": ["LayananMahasiswaItem"],
                    "score": 0.35,
                }
            ]
        )
        results = service.keyword_search("layanan", limit=7)

        assert len(results) == 1
        assert results[0].title == "Layanan"
        assert results[0].matched_by == "keyword"
        connection.run_query.assert_called_once()
        params = connection.run_query.call_args.args[1]
        assert params["query_text"] == "layanan"
        assert params["limit"] == 7
        assert not params.get("labels")
        assert params.get("min_score") is None
        assert not params.get("source")
        assert not params.get("jenjang")


class TestNeo4jServiceVectorSearchFilters:
    """Verifikasi bahwa filter baru diteruskan dengan benar ke connection.run_query."""

    def test_vector_search_passes_labels_filter(self):
        service, connection = _make_service()
        service.vector_search([0.1, 0.2], top_k_per_index=3, labels=["Beasiswa"])

        for c in connection.run_query.call_args_list:
            params = c.args[1]
            assert "labels" in params
            assert params["labels"] == ["Beasiswa"]

    def test_vector_search_labels_none_not_passed_or_is_none(self):
        """Jika labels=None, parameter tidak boleh menyebabkan filter WHERE di query."""
        service, connection = _make_service()
        service.vector_search([0.1, 0.2], top_k_per_index=3, labels=None)

        for c in connection.run_query.call_args_list:
            params = c.args[1]
            # Boleh tidak ada key sama sekali, atau nilainya None/[]
            assert params.get("labels") in (None, [], "")

    def test_vector_search_multiple_labels_passed_correctly(self):
        service, connection = _make_service()
        service.vector_search(
            [0.1, 0.2], top_k_per_index=3, labels=["Beasiswa", "Akademik"]
        )

        params = connection.run_query.call_args_list[0].args[1]
        assert set(params["labels"]) == {"Beasiswa", "Akademik"}

    def test_vector_search_passes_min_score(self):
        service, connection = _make_service()
        service.vector_search([0.1, 0.2], top_k_per_index=3, min_score=0.75)

        for c in connection.run_query.call_args_list:
            params = c.args[1]
            assert "min_score" in params
            assert params["min_score"] == pytest.approx(0.75)

    def test_vector_search_min_score_zero_is_passed(self):
        """min_score=0.0 adalah nilai valid dan harus diteruskan (bukan diabaikan)."""
        service, connection = _make_service()
        service.vector_search([0.1, 0.2], top_k_per_index=3, min_score=0.0)

        for c in connection.run_query.call_args_list:
            params = c.args[1]
            assert "min_score" in params
            assert params["min_score"] == pytest.approx(0.0)

    def test_vector_search_min_score_none_not_applied(self):
        service, connection = _make_service()
        service.vector_search([0.1, 0.2], top_k_per_index=3, min_score=None)

        for c in connection.run_query.call_args_list:
            params = c.args[1]
            assert params.get("min_score") is None

    def test_vector_search_passes_source(self):
        service, connection = _make_service()
        service.vector_search([0.1, 0.2], top_k_per_index=3, source="cs.ui.ac.id")

        for c in connection.run_query.call_args_list:
            params = c.args[1]
            assert "source" in params
            assert params["source"] == "cs.ui.ac.id"

    def test_vector_search_source_none_not_applied(self):
        service, connection = _make_service()
        service.vector_search([0.1, 0.2], top_k_per_index=3, source=None)

        for c in connection.run_query.call_args_list:
            params = c.args[1]
            assert params.get("source") in (None, "")

    def test_vector_search_passes_jenjang(self):
        service, connection = _make_service()
        service.vector_search([0.1, 0.2], top_k_per_index=3, jenjang="S1")

        for c in connection.run_query.call_args_list:
            params = c.args[1]
            assert "jenjang" in params
            assert params["jenjang"] == "S1"

    def test_vector_search_jenjang_none_not_applied(self):
        service, connection = _make_service()
        service.vector_search([0.1, 0.2], top_k_per_index=3, jenjang=None)

        for c in connection.run_query.call_args_list:
            params = c.args[1]
            assert params.get("jenjang") in (None, "")

    def test_vector_search_all_filters_passed_together(self):
        service, connection = _make_service()
        service.vector_search(
            [0.1, 0.2],
            top_k_per_index=5,
            labels=["Beasiswa"],
            min_score=0.7,
            source="cs.ui.ac.id",
            jenjang="S2",
        )

        for c in connection.run_query.call_args_list:
            params = c.args[1]
            assert params["labels"] == ["Beasiswa"]
            assert params["min_score"] == pytest.approx(0.7)
            assert params["source"] == "cs.ui.ac.id"
            assert params["jenjang"] == "S2"
            # Pastikan parameter dasar tetap ada
            assert "embedding" in params
            assert "top_k" in params
            assert "index_name" in params

    def test_vector_search_all_filters_none_still_passes_base_params(self):
        """Filter None tidak boleh menghapus parameter dasar (embedding, top_k, index_name)."""
        service, connection = _make_service()
        service.vector_search(
            [0.5, 0.5],
            top_k_per_index=4,
            labels=None,
            min_score=None,
            source=None,
            jenjang=None,
        )

        for c in connection.run_query.call_args_list:
            params = c.args[1]
            assert params["embedding"] == [0.5, 0.5]
            assert params["top_k"] == 4
            assert "index_name" in params

    def test_vector_search_filter_applied_to_every_index(self):
        """Filter harus konsisten dikirim ke semua VECTOR_INDEXES, bukan hanya sebagian."""
        service, connection = _make_service()
        service.vector_search(
            [0.1, 0.2], top_k_per_index=3, labels=["Akademik"], min_score=0.6
        )

        assert connection.run_query.call_count == len(VECTOR_INDEXES)
        called_indexes = [
            c.args[1]["index_name"] for c in connection.run_query.call_args_list
        ]
        assert set(called_indexes) == set(VECTOR_INDEXES)

        for c in connection.run_query.call_args_list:
            params = c.args[1]
            assert params["labels"] == ["Akademik"]
            assert params["min_score"] == pytest.approx(0.6)


class TestNeo4jServiceKeywordSearchFilters:
    """Verifikasi filter baru pada keyword_search."""

    def test_keyword_search_passes_labels(self):
        service, connection = _make_service()
        service.keyword_search("beasiswa", limit=10, labels=["Beasiswa"])

        params = connection.run_query.call_args.args[1]
        assert "labels" in params
        assert params["labels"] == ["Beasiswa"]

    def test_keyword_search_labels_none_not_applied(self):
        service, connection = _make_service()
        service.keyword_search("beasiswa", limit=10, labels=None)

        params = connection.run_query.call_args.args[1]
        assert params.get("labels") in (None, [], "")

    def test_keyword_search_passes_min_score(self):
        service, connection = _make_service()
        service.keyword_search("beasiswa", limit=10, min_score=0.4)

        params = connection.run_query.call_args.args[1]
        assert "min_score" in params
        assert params["min_score"] == pytest.approx(0.4)

    def test_keyword_search_min_score_zero_is_passed(self):
        service, connection = _make_service()
        service.keyword_search("beasiswa", limit=10, min_score=0.0)

        params = connection.run_query.call_args.args[1]
        assert params["min_score"] == pytest.approx(0.0)

    def test_keyword_search_min_score_none_not_applied(self):
        service, connection = _make_service()
        service.keyword_search("beasiswa", limit=10, min_score=None)

        params = connection.run_query.call_args.args[1]
        assert params.get("min_score") is None

    def test_keyword_search_passes_source(self):
        service, connection = _make_service()
        service.keyword_search("beasiswa", limit=10, source="cs.ui.ac.id")

        params = connection.run_query.call_args.args[1]
        assert "source" in params
        assert params["source"] == "cs.ui.ac.id"

    def test_keyword_search_source_none_not_applied(self):
        service, connection = _make_service()
        service.keyword_search("beasiswa", limit=10, source=None)

        params = connection.run_query.call_args.args[1]
        assert params.get("source") in (None, "")

    def test_keyword_search_passes_jenjang(self):
        service, connection = _make_service()
        service.keyword_search("beasiswa", limit=10, jenjang="S1")

        params = connection.run_query.call_args.args[1]
        assert "jenjang" in params
        assert params["jenjang"] == "S1"

    def test_keyword_search_jenjang_none_not_applied(self):
        service, connection = _make_service()
        service.keyword_search("beasiswa", limit=10, jenjang=None)

        params = connection.run_query.call_args.args[1]
        assert params.get("jenjang") in (None, "")

    def test_keyword_search_all_filters_passed_together(self):
        service, connection = _make_service()
        service.keyword_search(
            "mahasiswa",
            limit=15,
            labels=["Akademik"],
            min_score=0.3,
            source="cs.ui.ac.id",
            jenjang="S1",
        )

        params = connection.run_query.call_args.args[1]
        assert params["query_text"] == "mahasiswa"
        assert params["limit"] == 15
        assert params["labels"] == ["Akademik"]
        assert params["min_score"] == pytest.approx(0.3)
        assert params["source"] == "cs.ui.ac.id"
        assert params["jenjang"] == "S1"

    def test_keyword_search_all_filters_none_only_base_params(self):
        """Filter None → hanya query_text dan limit yang wajib ada."""
        service, connection = _make_service()
        service.keyword_search(
            "layanan",
            limit=5,
            labels=None,
            min_score=None,
            source=None,
            jenjang=None,
        )

        params = connection.run_query.call_args.args[1]
        assert params["query_text"] == "layanan"
        assert params["limit"] == 5

    def test_keyword_search_rows_mapped_correctly_with_filters(self):
        """Hasil dari DB tetap dipetakan ke RetrievedNode dengan benar meski ada filter."""
        service, _ = _make_service(
            rows=[
                _make_row(
                    title="Beasiswa UI",
                    tautan="https://cs.ui.ac.id/beasiswa",
                    labels=["Beasiswa"],
                    score=0.72,
                ),
            ]
        )
        results = service.keyword_search(
            "beasiswa", limit=5, labels=["Beasiswa"], min_score=0.5
        )

        assert len(results) == 1
        assert results[0].title == "Beasiswa UI"
        assert results[0].matched_by == "keyword"
        assert results[0].score == pytest.approx(0.72)
        assert results[0].labels == ["Beasiswa"]

    def test_vector_search_rows_mapped_correctly_with_filters(self):
        """Hasil vector search tetap dipetakan ke RetrievedNode dengan benar meski ada filter."""
        service, _ = _make_service(
            rows=[_make_row(title="Akademik S2", labels=["S2", "Akademik"], score=0.91)]
        )
        results = service.vector_search(
            [0.1, 0.2], top_k_per_index=3, labels=["Akademik"], jenjang="S2"
        )

        assert all(r.matched_by == "vector" for r in results)
        assert any(r.title == "Akademik S2" for r in results)


class TestNeo4jServiceChunksSearch:
    def test_vector_search_chunks_maps_rows_and_passes_params(self):
        service, connection = _make_service(
            rows=[
                {
                    "title": "Akreditasi",
                    "tautan": "https://example.com/a",
                    "snippet": "snippet a",
                    "labels": ["Akreditasi"],
                    "score": 0.87,
                }
            ]
        )

        results = service.vector_search_chunks(
            embedding=[0.3, 0.4],
            top_k_per_index=6,
            labels=["Akreditasi"],
            min_score=0.5,
            source="cs.ui.ac.id",
            jenjang="S1",
        )

        assert len(results) == 1
        assert results[0].title == "Akreditasi"
        assert results[0].tautan == "https://example.com/a"
        assert results[0].snippet == "snippet a"
        assert results[0].labels == ["Akreditasi"]
        assert results[0].score == pytest.approx(0.87)
        assert results[0].matched_by == "vector"

        connection.run_query.assert_called_once()
        params = connection.run_query.call_args.args[1]
        assert params["index_name"] == "chat_chunk_embedding_idx"
        assert params["top_k"] == 6
        assert params["embedding"] == [0.3, 0.4]
        assert params["labels"] == ["Akreditasi"]
        assert params["min_score"] == pytest.approx(0.5)
        assert params["source"] == "cs.ui.ac.id"
        assert params["jenjang"] == "S1"

        query = connection.run_query.call_args.args[0]
        assert "FROM_SOURCE" in query
        assert "HAS_TAG" in query

    def test_vector_search_chunks_row_defaults_when_fields_missing(self):
        service, _ = _make_service(rows=[{}])

        results = service.vector_search_chunks(embedding=[0.1], top_k_per_index=3)

        assert len(results) == 1
        assert results[0].title == "chunk-unknown"
        assert results[0].tautan == ""
        assert results[0].snippet == ""
        assert results[0].labels == []
        assert results[0].score == pytest.approx(0.0)
        assert results[0].matched_by == "vector"

    def test_keyword_search_chunks_maps_rows_and_passes_params(self):
        service, connection = _make_service(
            rows=[
                {
                    "title": "Beasiswa",
                    "tautan": "https://example.com/b",
                    "snippet": "snippet b",
                    "labels": ["Beasiswa"],
                    "score": 2.4,
                }
            ]
        )

        results = service.keyword_search_chunks(
            query_text="beasiswa",
            limit=9,
            labels=["Beasiswa"],
            min_score=0.2,
            source="fasilkom.ui.ac.id",
            jenjang="S2",
        )

        assert len(results) == 1
        assert results[0].title == "Beasiswa"
        assert results[0].tautan == "https://example.com/b"
        assert results[0].snippet == "snippet b"
        assert results[0].labels == ["Beasiswa"]
        assert results[0].score == pytest.approx(2.4)
        assert results[0].matched_by == "keyword"

        connection.run_query.assert_called_once()
        params = connection.run_query.call_args.args[1]
        assert params["chunk_index"] == "chat_chunk_text_idx"
        assert params["tag_index"] == "chat_tag_text_idx"
        assert params["query_text"] == "beasiswa"
        assert params["limit"] == 9
        assert params["labels"] == ["Beasiswa"]
        assert params["min_score"] == pytest.approx(0.2)
        assert params["source"] == "fasilkom.ui.ac.id"
        assert params["jenjang"] == "S2"

        query = connection.run_query.call_args.args[0]
        assert "UNION" in query
        assert "chat_chunk_text_idx" not in query

    def test_keyword_search_chunks_row_defaults_when_fields_missing(self):
        service, _ = _make_service(rows=[{}])

        results = service.keyword_search_chunks(query_text="x", limit=4)

        assert len(results) == 1
        assert results[0].title == "chunk-unknown"
        assert results[0].tautan == ""
        assert results[0].snippet == ""
        assert results[0].labels == []
        assert results[0].score == pytest.approx(0.0)
        assert results[0].matched_by == "keyword"

    def test_upsert_layout_node_queries_correctly(self):
        service, connection = _make_service()
        service.upsert_layout_node(
            slug="test-slug", title="Test Page", embedding=[0.5, 0.5]
        )

        connection.run_query.assert_called_once()
        query, params = connection.run_query.call_args.args
        assert "MERGE (n:LayoutPage {slug: $slug})" in query
        assert params["slug"] == "test-slug"
        assert params["title"] == "Test Page"
        assert params["embedding"] == [0.5, 0.5]
        assert "'/v1/layout/page/' + $slug" in query
