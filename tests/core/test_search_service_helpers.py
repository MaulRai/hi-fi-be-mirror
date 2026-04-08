from core.schemas.search import RelatedPage
from core.services.neo4j_service import RetrievedNode
from core.services.search_service import SearchService


def test_strip_question_words_and_classify():
    svc = SearchService()
    assert svc._strip_question_words("apa itu computer") == "itu computer"
    assert svc._classify_query("this is a long query with many words") == "HYBRID"
    assert svc._classify_query("short query") == "KEYWORD"


def test_build_strict_query_returns_original_when_no_words():
    svc = SearchService()
    assert svc._build_strict_query("!!!") == "!!!"
    assert svc._build_strict_query("a b") == "+a +b"


def test_vector_search_handles_embedding_failure(monkeypatch):
    class BadEmbService(SearchService):
        def _get_embeddings(self):
            raise RuntimeError("embed fail")

    svc = BadEmbService()
    out = svc._vector_search("q", top_k_vector=3, min_threshold=0.0)
    assert out == []


def test_combine_reserved_and_hybrid_topk_truncation():
    svc = SearchService()
    # create fake RelatedPage objects
    pages = []
    for i in range(5):
        pages.append(
            RelatedPage(
                title=f"R{i}",
                tautan=f"https://x/{i}",
                score=1.0,
                labels=["a"],
                snippet="s",
                matched_by="reserved",
            )
        )
    # hybrid empty
    combined = svc._combine_reserved_and_hybrid(reserved=pages, hybrid=[], top_k=3)
    assert len(combined) == 3


def test_merge_candidates_and_matched_by_order():
    svc = SearchService()
    nodes = [
        RetrievedNode(
            title="A",
            tautan="https://a/",
            snippet="s",
            labels=["L"],
            score=0.2,
            matched_by="vector",
        ),
        RetrievedNode(
            title="A",
            tautan="https://a/",
            snippet="s2",
            labels=["L"],
            score=0.8,
            matched_by="keyword",
        ),
        RetrievedNode(
            title="B",
            tautan="",
            snippet="chunk",
            labels=["chunk"],
            score=0.5,
            matched_by="vector",
        ),
    ]
    merged = svc._merge_candidates(candidates=nodes, include_without_tautan=True)
    # expect two pages (A and B), A should have score from best node (0.8)
    assert any(p.title == "A" and p.score == 0.8 for p in merged)
    # matched_by for A should be keyword+vector (keyword ordered before vector)
    a = next(p for p in merged if p.title == "A")
    assert a.matched_by == "keyword+vector"


def test_matches_source_host_and_filter():
    svc = SearchService()
    p = RelatedPage(
        title="T",
        tautan="https://sub.example.com/path",
        score=0.2,
        labels=["x"],
        snippet="s",
        matched_by="vector",
    )
    assert svc._matches_source_host(p, "example.com") is True
    assert svc._filter_by_source_host([p], None) == [p]


def test_numeric_wrappers_in_search_service():
    svc = SearchService()

    # 1. _normalize_snippet
    snippet = "a " * 300
    norm_snippet = svc._normalize_snippet(snippet, max_len=10)
    assert len(norm_snippet) <= 13  # 10 char + "..."

    # 2. _extract_numeric_tokens
    tokens = svc._extract_numeric_tokens("semester 2")
    assert "2" in tokens

    # 3. _extract_numeric_phrases
    phrases = svc._extract_numeric_phrases("semester 2")
    assert "semester 2" in phrases

    # 4. _is_numeric_candidate_compatible
    is_compat = svc._is_numeric_candidate_compatible(
        text_norm="semester 2 test",
        query_numbers={"2"},
        query_numeric_phrases={"semester 2"},
    )
    assert is_compat is True

    # 5. _filter_numeric_incompatible_candidates
    candidates = [
        RetrievedNode(
            title="Sem 2",
            tautan="",
            snippet="semester 2",
            labels=[],
            score=0.5,
            matched_by="vector",
        ),
        RetrievedNode(
            title="Sem 5",
            tautan="",
            snippet="semester 5",
            labels=[],
            score=0.5,
            matched_by="vector",
        ),
    ]
    filtered = svc._filter_numeric_incompatible_candidates(
        candidates, "mata kuliah semester 2"
    )
    assert len(filtered) == 1
    assert "Sem 2" in filtered[0].title

    # 6. _score_numeric_relevance
    page = RelatedPage(
        title="A",
        tautan="",
        snippet="semester 2",
        labels=[],
        score=0.5,
        matched_by="vector",
    )
    score = svc._score_numeric_relevance(page, {"2"}, {"semester 2"})
    assert score > 0.0
