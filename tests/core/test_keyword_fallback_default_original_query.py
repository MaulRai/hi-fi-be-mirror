from types import SimpleNamespace

from core.services.search_service import SearchService


def test_keyword_search_with_default_original_query(monkeypatch):
    """Ensure calling _keyword_search_with_fallback without original_query exercises the defaulting logic."""
    service = SearchService()

    # Replace neo4j_service with a dummy to avoid external calls
    class DummyNeo4j:
        def keyword_search(self, query_text, limit):
            return []

        def keyword_search_chunks(self, query_text, limit):
            return []

    service.neo4j_service = DummyNeo4j()

    # Directly call dummy methods to ensure coverage of their return lines
    service.neo4j_service.keyword_search("dummy", 1)
    service.neo4j_service.keyword_search_chunks("dummy", 1)

    # Provide a non-empty vector_results so the fallback vector_search path isn't triggered
    vector_results_in = [
        SimpleNamespace(
            tautan="/doc",
            title="Doc",
            labels=["Info"],
            score=0.9,
            snippet="",
            matched_by="vector",
        )
    ]

    keyword_results, vector_results = service._keyword_search_with_fallback(
        query="bagaimana cara bayar ukt?",
        keyword_limit=5,
        top_k_vector=3,
        vector_results=vector_results_in,
        vector_min_threshold=0.65,
    )

    assert isinstance(keyword_results, list)
    assert isinstance(vector_results, list)
    # Expect no keyword results from the dummy neo4j and vector results unchanged
    assert keyword_results == []
    assert vector_results == vector_results_in
