# ruff: noqa: E501

from unittest.mock import MagicMock

from core.services.neo4j_service import FULLTEXT_INDEX_NAME, Neo4jService, VECTOR_INDEXES


class TestNeo4jService:
    def test_vector_search_queries_all_indexes(self):
        connection = MagicMock()
        connection.run_query.return_value = [
            {
                "title": "Judul",
                "tautan": "https://example.com",
                "snippet": "contoh",
                "labels": ["Berita"],
                "score": 0.88,
            }
        ]

        service = Neo4jService(connection)
        results = service.vector_search([0.1, 0.2], top_k_per_index=2)

        assert len(results) == len(VECTOR_INDEXES)
        assert all(item.matched_by == "vector" for item in results)
        assert connection.run_query.call_count == len(VECTOR_INDEXES)

        first_call_kwargs = connection.run_query.call_args_list[0].args[1]
        assert first_call_kwargs["index_name"] == VECTOR_INDEXES[0]
        assert first_call_kwargs["top_k"] == 2
        assert first_call_kwargs["embedding"] == [0.1, 0.2]

    def test_keyword_search_maps_rows(self):
        connection = MagicMock()
        connection.run_query.return_value = [
            {
                "title": "Layanan",
                "tautan": "",
                "snippet": "layanan mahasiswa",
                "labels": ["LayananMahasiswaItem"],
                "score": 0.35,
            }
        ]

        service = Neo4jService(connection)
        results = service.keyword_search("layanan", limit=7)

        assert len(results) == 1
        assert results[0].title == "Layanan"
        assert results[0].matched_by == "keyword"
        connection.run_query.assert_called_once()
        params = connection.run_query.call_args.args[1]
        assert params == {
            "index_name": FULLTEXT_INDEX_NAME,
            "query_text": "layanan",
            "limit": 7,
        }

    def test_keyword_search_falls_back_to_contains_when_fulltext_fails(self):
        connection = MagicMock()
        connection.run_query.side_effect = [RuntimeError("index missing"), [
            {
                "title": "Fallback Layanan",
                "tautan": "https://example.com/fallback",
                "snippet": "fallback",
                "labels": ["LayananMahasiswaItem"],
                "score": 0.35,
            }
        ]]

        service = Neo4jService(connection)
        results = service.keyword_search("layanan", limit=5)

        assert len(results) == 1
        assert results[0].title == "Fallback Layanan"
        assert connection.run_query.call_count == 2
        first_params = connection.run_query.call_args_list[0].args[1]
        second_params = connection.run_query.call_args_list[1].args[1]
        assert first_params == {
            "index_name": FULLTEXT_INDEX_NAME,
            "query_text": "layanan",
            "limit": 5,
        }
        assert second_params == {"query_text": "layanan", "limit": 5}
