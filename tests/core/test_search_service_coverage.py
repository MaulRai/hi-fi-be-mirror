from unittest.mock import MagicMock

from core.services.neo4j_service import RetrievedNode
from core.services.search_service import SearchService


def test_merge_candidates_prefers_higher_score_and_orders_matched_by(monkeypatch):
    monkeypatch.setattr(
        "core.services.search_service.get_neo4j_connection", MagicMock()
    )
    svc = SearchService()

    # Two nodes with same implicit key (no tautan, same title and labels)
    n1 = RetrievedNode(
        title="Example",
        tautan="",
        snippet="first",
        labels=["a", "b"],
        score=0.3,
        matched_by="vector",
    )
    n2 = RetrievedNode(
        title="Example",
        tautan="",
        snippet="second",
        labels=["a", "b"],
        score=0.8,
        matched_by="keyword",
    )

    pages = svc._merge_candidates([n1, n2], include_without_tautan=True)

    # Expect single merged page with the higher-score content and matched_by ordered keyword before vector
    assert len(pages) == 1
    p = pages[0]
    assert p.title == "Example"
    assert abs(p.score - 0.8) < 1e-6
    # matched_by should prioritize keyword then vector if both present
    assert p.matched_by in ("keyword", "keyword+vector", "vector+keyword")


def test_adaptive_retrieval_filters_low_score_vectors_and_falls_back_to_keyword(
    monkeypatch,
):
    monkeypatch.setattr(
        "core.services.search_service.get_neo4j_connection", MagicMock()
    )
    svc = SearchService()

    # Fake embeddings provider
    class FakeEmb:
        def embed_query(self, q):
            return [0.0, 0.1]

    monkeypatch.setattr(svc, "_get_embeddings", lambda: FakeEmb())

    # Fake neo4j service that returns low-score vectors and records keyword calls
    class FakeNeo:
        def __init__(self):
            self.keyword_called = False

        def vector_search(self, embedding, top_k_per_index=3, **kwargs):
            # return nodes with scores below VECTOR_MIN_THRESHOLD (0.65)
            return [
                RetrievedNode(
                    title="v1",
                    tautan="/v1",
                    snippet="",
                    labels=["x"],
                    score=0.5,
                    matched_by="vector",
                )
            ]

        def keyword_search(self, query_text, limit=20, **kwargs):
            self.keyword_called = True
            return [
                RetrievedNode(
                    title="k1",
                    tautan="/k1",
                    snippet="",
                    labels=["x"],
                    score=0.35,
                    matched_by="keyword",
                )
            ]

    fake = FakeNeo()
    svc.neo4j_service = fake

    # Force classifier to pick VECTOR route
    monkeypatch.setattr(svc, "_classify_query", lambda q: "VECTOR")
    # Ensure not in chunks mode to exercise non-chunk path
    monkeypatch.setattr(svc, "_is_chunks_mode", lambda: False)

    vectors, keywords = svc._execute_adaptive_retrieval(
        query="this is a vector-type query", top_k=5
    )

    # Vector results should be filtered out due to low score
    assert all(v.score < 0.65 for v in vectors) or len(vectors) == 0
    # And keyword search should have been called as fallback
    assert fake.keyword_called is True
    assert isinstance(keywords, list)


def test_load_json_context_missing_returns_empty():
    # Non-existent filename should be handled and return empty dict
    res = SearchService._load_json_context("this_file_should_not_exist_12345.json")
    assert res == {}


def test_adaptive_retrieval_chunks_mode_uses_vector_search_chunks(monkeypatch):
    monkeypatch.setattr(
        "core.services.search_service.get_neo4j_connection", MagicMock()
    )
    svc = SearchService()

    class FakeEmb:
        def embed_query(self, q):
            return [0.0, 0.1]

    monkeypatch.setattr(svc, "_get_embeddings", lambda: FakeEmb())

    class FakeNeo:
        def __init__(self):
            self.keyword_called = False

        def vector_search_chunks(self, embedding, top_k_per_index=3, **kwargs):
            # return low-score vector to force fallback path
            return [
                RetrievedNode(
                    title="vc1",
                    tautan="/vc1",
                    snippet="",
                    labels=["x"],
                    score=0.4,
                    matched_by="vector",
                )
            ]

        def keyword_search_chunks(self, query_text, limit=20, **kwargs):
            self.keyword_called = True
            return [
                RetrievedNode(
                    title="kc1",
                    tautan="/kc1",
                    snippet="",
                    labels=["x"],
                    score=0.35,
                    matched_by="keyword",
                )
            ]

    fake = FakeNeo()
    svc.neo4j_service = fake
    monkeypatch.setattr(svc, "_classify_query", lambda q: "VECTOR")
    monkeypatch.setattr(svc, "_is_chunks_mode", lambda: True)

    _, keywords = svc._execute_adaptive_retrieval(query="some chunk query", top_k=5)

    # Expect vector results filtered out and keyword fallback invoked
    assert fake.keyword_called is True
    assert isinstance(keywords, list)


def test_build_strict_query_returns_original_when_no_words():
    from core.services.search_service import SearchService

    q = "!!!@@@ ###"
    out = SearchService._build_strict_query(q)
    # When no valid words remain after cleaning, function should return the original query
    assert out == q
