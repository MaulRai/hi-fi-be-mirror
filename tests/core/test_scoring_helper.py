from core.schemas.search import RelatedPage
from core.services.search_module.normalize_helper import SearchNormalizeHelper
from core.services.search_module.scoring_helper import SearchScoringHelper


def make_page(title, snippet, labels, score, matched_by):
    return RelatedPage(
        title=title,
        snippet=snippet,
        labels=labels,
        score=score,
        tautan=None,
        matched_by=matched_by,
    )


def test_score_numeric_relevance_number_overlap_exact_match():
    page = make_page(
        "Kurikulum Semester 2",
        "isi kurikulum semester 2",
        ["Semester 2"],
        0.5,
        "vector",
    )
    query_numbers = {"2"}
    query_phrases = set()
    ns = SearchNormalizeHelper.normalize_text
    score = SearchScoringHelper.score_numeric_relevance(
        page=page,
        query_numbers=query_numbers,
        query_numeric_phrases=query_phrases,
        normalize_text=ns,
        numeric_context_terms={"semester"},
    )
    # Expect 0.35 for one overlap + 0.2 because overlap equals query_numbers
    assert abs(score - 0.55) < 1e-6


def test_score_numeric_relevance_phrase_hit_and_number():
    page = make_page(
        "Kurikulum", "kurikulum semester 2 lengkap", ["Semester"], 0.2, "vector"
    )
    query_numbers = {"2"}
    query_phrases = {"semester 2"}
    ns = SearchNormalizeHelper.normalize_text
    score = SearchScoringHelper.score_numeric_relevance(
        page=page,
        query_numbers=query_numbers,
        query_numeric_phrases=query_phrases,
        normalize_text=ns,
        numeric_context_terms={"semester"},
    )
    # 0.35 (overlap) + 0.2 (complete overlap) + 1.0 (phrase hit)
    assert abs(score - 1.55) < 1e-6


def test_score_numeric_relevance_context_term_penalty_when_phrase_expected_but_missing():
    page = make_page("Info", "sistem informasi semester", ["info"], 0.1, "vector")
    query_numbers = {"2"}
    query_phrases = {"semester 2"}
    ns = SearchNormalizeHelper.normalize_text
    score = SearchScoringHelper.score_numeric_relevance(
        page=page,
        query_numbers=query_numbers,
        query_numeric_phrases=query_phrases,
        normalize_text=ns,
        numeric_context_terms={"semester"},
    )
    # No phrase hits, but page contains context term -> penalty -0.25
    assert abs(score + 0.25) < 1e-6


def test_score_numeric_relevance_reserved_penalty_without_number_overlap():
    page = make_page(
        "Reserved Page", "halaman jurusan umum", ["ReservedIntent"], 0.3, "reserved"
    )
    query_numbers = {"2"}
    query_phrases = set()
    ns = SearchNormalizeHelper.normalize_text
    score = SearchScoringHelper.score_numeric_relevance(
        page=page,
        query_numbers=query_numbers,
        query_numeric_phrases=query_phrases,
        normalize_text=ns,
        numeric_context_terms={"semester"},
    )
    # reserved and no number overlap -> -1.0
    assert abs(score + 1.0) < 1e-6


def test_rerank_pages_for_numeric_query_no_numbers_returns_original_order():
    p1 = make_page("A", "a", ["x"], 0.2, "vector")
    p2 = make_page("B", "b", ["y"], 0.9, "vector")
    pages = [p1, p2]
    ns = SearchNormalizeHelper.normalize_text
    out = SearchScoringHelper.rerank_pages_for_numeric_query(
        pages=pages,
        query="no numbers",
        normalize_text=ns,
        numeric_context_terms={"semester"},
    )
    assert out == pages


def test_rerank_pages_for_numeric_query_orders_by_bonus():
    # page A low base score but strong numeric match
    pA = make_page(
        "Kurikulum Semester 2", "kurikulum semester 2", ["Semester 2"], 0.5, "vector"
    )
    # page B higher base score but no numeric match
    pB = make_page("General Info", "informasi umum", ["info"], 0.9, "vector")
    pages = [pB, pA]  # reversed intentionally
    ns = SearchNormalizeHelper.normalize_text
    out = SearchScoringHelper.rerank_pages_for_numeric_query(
        pages=pages,
        query="semester 2",
        normalize_text=ns,
        numeric_context_terms={"semester"},
    )
    assert out[0].title == pA.title
