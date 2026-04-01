from core.services.search_service import SearchService


def test_search_service_neo4j_init_fallback(monkeypatch):
    """If get_neo4j_connection raises, SearchService should fall back to a dummy connection."""

    def _raise():
        raise RuntimeError("missing env")

    # Patch the symbol used by SearchService (it imports the function directly)
    monkeypatch.setattr("core.services.search_service.get_neo4j_connection", _raise)

    svc = SearchService()

    # The fallback connection should have a run_query method that returns []
    conn = svc.neo4j_service.connection
    assert hasattr(conn, "run_query")
    assert conn.run_query("any") == []
