from unittest.mock import MagicMock

from core.services.neo4j_service import Neo4jService, VECTOR_INDEXES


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
        assert params == {"query_text": "layanan", "limit": 7}
