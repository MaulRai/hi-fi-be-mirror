from core.services.neo4j_service import RetrievedNode
from core.services.search_module.filter_helper import SearchFilterHelper
from core.services.search_module.match_helper import SearchMatchHelper
from core.services.search_module.normalize_helper import SearchNormalizeHelper
from core.services.search_module.numeric_helper import SearchNumericHelper


class StubGetHelper:
    def get_aliases_for_major(self, major: str):
        return ["Sistem Informasi"]

    def get_matched_jenjang(self, q: str):
        return []

    def get_matched_majors(self, q: str, jurusan: dict):
        return []


class StubAppendHelper:
    pass


def test_extract_numeric_phrases_and_tokens():
    text = "mata kuliah semester 2 sistem informasi"
    norm = SearchNormalizeHelper.normalize_text(text)
    phrases = SearchNumericHelper.extract_numeric_phrases(norm, {"semester", "smt"})
    assert "semester 2" in phrases

    tokens = SearchNumericHelper.extract_numeric_tokens(norm)
    assert "2" in tokens


def test_is_numeric_candidate_compatible_no_query_numbers():
    text = SearchNormalizeHelper.normalize_text("any page text semester 5")
    ok = SearchFilterHelper.is_numeric_candidate_compatible(
        text_norm=text,
        query_numbers=set(),
        query_numeric_phrases=set(),
        numeric_context_terms={"semester"},
    )
    assert ok is True


def test_is_numeric_candidate_compatible_disjoint_candidate_numbers_without_phrases():
    query_numbers = {"2"}
    text = SearchNormalizeHelper.normalize_text("informasi program studi semester 5")
    ok = SearchFilterHelper.is_numeric_candidate_compatible(
        text_norm=text,
        query_numbers=query_numbers,
        query_numeric_phrases=set(),
        numeric_context_terms={"semester"},
    )
    assert ok is False


def test_is_numeric_candidate_compatible_with_phrase_context_but_missing_phrase():
    query_numbers = {"2"}
    query_phrases = {"semester 2"}
    # candidate mentions the context term but not the specific phrase/number
    text = SearchNormalizeHelper.normalize_text("sistem informasi semester")
    ok = SearchFilterHelper.is_numeric_candidate_compatible(
        text_norm=text,
        query_numbers=query_numbers,
        query_numeric_phrases=query_phrases,
        numeric_context_terms={"semester"},
    )
    assert ok is False


def test_filter_numeric_incompatible_candidates_no_numbers_returns_all():
    candidates = [
        RetrievedNode(
            title="A",
            tautan="",
            snippet="snippet",
            labels=["Label"],
            score=0.5,
            matched_by="vector",
        )
    ]
    out = SearchFilterHelper.filter_numeric_incompatible_candidates(
        candidates=candidates,
        query="no numbers here",
        normalize_text=SearchNormalizeHelper.normalize_text,
        numeric_context_terms={"semester"},
    )
    assert out == candidates


def test_contains_phrase_or_typo_empty_phrase_returns_false():
    assert SearchMatchHelper.contains_phrase_or_typo("some query", "") is False


def test_contains_phrase_or_typo_exact_match():
    q = SearchNormalizeHelper.normalize_text("jurusan sarjana sistem informasi")
    assert SearchMatchHelper.contains_phrase_or_typo(q, "sistem informasi") is True


def test_is_simple_reserved_jurusan_query_all_consumed():
    get_helper = StubGetHelper()
    append_helper = StubAppendHelper()
    normalize = SearchNormalizeHelper.normalize_text
    helper = SearchMatchHelper(
        reserved_data={},
        get_helper=get_helper,
        append_helper=append_helper,
        normalize_text=normalize,
    )

    # Query that contains only allowed phrases + jenjang + major
    query_norm = normalize("jurusan sarjana sistem informasi")
    matched_jenjang = ["Sarjana"]
    matched_majors = ["sistem informasi"]
    assert helper._is_simple_reserved_jurusan_query(
        query_norm, matched_jenjang, matched_majors
    )


def test_is_simple_reserved_jurusan_query_not_all_consumed():
    get_helper = StubGetHelper()
    append_helper = StubAppendHelper()
    normalize = SearchNormalizeHelper.normalize_text
    helper = SearchMatchHelper(
        reserved_data={},
        get_helper=get_helper,
        append_helper=append_helper,
        normalize_text=normalize,
    )

    query_norm = normalize("mata kuliah semester 2 sistem informasi")
    matched_jenjang = []
    matched_majors = ["sistem informasi"]
    assert (
        helper._is_simple_reserved_jurusan_query(
            query_norm, matched_jenjang, matched_majors
        )
        is False
    )


def test_contains_phrase_or_typo_multiword_not_found_returns_false():
    q = SearchNormalizeHelper.normalize_text("this query does not contain the phrase")
    # multi-word phrase not present -> should return False (window_size > 1 branch)
    assert SearchMatchHelper.contains_phrase_or_typo(q, "program studi") is False


def test_contains_phrase_or_typo_query_shorter_than_phrase_returns_false():
    q = SearchNormalizeHelper.normalize_text("sistem")
    # phrase longer than query tokens -> should return False
    assert SearchMatchHelper.contains_phrase_or_typo(q, "sistem informasi") is False


def test_match_reserved_general_handles_typo_and_skips_nonstring_entries(tmp_path):
    # reserved data includes non-string entries which should be skipped
    reserved = {
        "jurusan": {},
        123: "should-skip",
        "beasiswa": "https://cs.ui.ac.id/beasiswa/",
        "bad": 456,
    }
    get_helper = StubGetHelper()
    append_helper = StubAppendHelper()
    normalize = SearchNormalizeHelper.normalize_text
    helper = SearchMatchHelper(
        reserved_data=reserved,
        get_helper=get_helper,
        append_helper=append_helper,
        normalize_text=normalize,
    )

    # Typo in query should still match "beasiswa"
    q = normalize("beaiswa")
    results = helper.match_reserved_general(q)
    assert any(r.title.lower() == "beasiswa" for r in results)


def test_consume_phrase_tokens_empty_phrase_no_changes():
    tokens = ["a", "b", "c"]
    consumed = [False] * len(tokens)
    SearchMatchHelper._consume_phrase_tokens(tokens, "", consumed)
    assert consumed == [False, False, False]


def test_consume_phrase_tokens_marks_consumed_for_phrase():
    tokens = "jurusan sistem informasi".split()
    consumed = [False] * len(tokens)
    SearchMatchHelper._consume_phrase_tokens(tokens, "sistem informasi", consumed)
    assert consumed == [False, True, True]


def test_is_simple_reserved_jurusan_query_empty_tokens_returns_false():
    get_helper = StubGetHelper()
    append_helper = StubAppendHelper()
    normalize = SearchNormalizeHelper.normalize_text
    helper = SearchMatchHelper(
        reserved_data={},
        get_helper=get_helper,
        append_helper=append_helper,
        normalize_text=normalize,
    )
    assert helper._is_simple_reserved_jurusan_query("", [], []) is False


def test_contains_phrase_or_typo_single_token_fuzzy_match():
    q = SearchNormalizeHelper.normalize_text("beaiswa")
    assert SearchMatchHelper.contains_phrase_or_typo(q, "beasiswa") is True


def test_match_reserved_jurusan_stub_coverage():
    # this covers the stub methods inside the StubGetHelper
    get_helper = StubGetHelper()
    append_helper = StubAppendHelper()
    normalize = SearchNormalizeHelper.normalize_text
    helper = SearchMatchHelper(
        reserved_data={"jurusan": {}},
        get_helper=get_helper,
        append_helper=append_helper,
        normalize_text=normalize,
    )

    res = helper.match_reserved_jurusan("some query")
    assert res == []
