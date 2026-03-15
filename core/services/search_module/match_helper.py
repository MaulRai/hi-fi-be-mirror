from difflib import SequenceMatcher

from core.schemas.search import RelatedPage
from core.services.search_module.append_helper import SearchAppendHelper
from core.services.search_module.get_helper import SearchGetHelper


class SearchMatchHelper:
    def __init__(
        self,
        *,
        reserved_data: dict,
        get_helper: SearchGetHelper,
        append_helper: SearchAppendHelper,
        normalize_text,
    ) -> None:
        self._reserved_data = reserved_data
        self._get_helper = get_helper
        self._append_helper = append_helper
        self._normalize_text = normalize_text

    @classmethod
    def contains_phrase_or_typo(
        cls, query_norm: str, phrase_norm: str, threshold: float = 0.86
    ) -> bool:
        if not phrase_norm:
            return False

        query_tokens = query_norm.split()
        phrase_tokens = phrase_norm.split()
        window_size = len(phrase_tokens)

        if window_size > 0 and len(query_tokens) >= window_size:
            for idx in range(len(query_tokens) - window_size + 1):
                if query_tokens[idx : idx + window_size] == phrase_tokens:
                    return True

        if window_size > 1:
            return False

        if window_size == 0 or len(query_tokens) < window_size:
            return False

        for idx in range(len(query_tokens) - window_size + 1):
            candidate = " ".join(query_tokens[idx : idx + window_size])
            if SequenceMatcher(None, candidate, phrase_norm).ratio() >= threshold:
                return True
        return False

    def match_reserved_jurusan(self, query_norm: str) -> list[RelatedPage]:
        jurusan = self._reserved_data.get("jurusan", {})
        if not isinstance(jurusan, dict):
            return []

        matched_jenjang = self._get_helper.get_matched_jenjang(query_norm)
        matched_majors = self._get_helper.get_matched_majors(query_norm, jurusan)

        results: list[RelatedPage] = []
        used_urls: set[str] = set()

        if matched_majors:
            self._append_helper.append_major_reserved_results(
                jurusan=jurusan,
                matched_majors=matched_majors,
                matched_jenjang=matched_jenjang,
                results=results,
                used_urls=used_urls,
            )
            return results

        if matched_jenjang:
            self._append_helper.append_jenjang_reserved_results(
                jurusan=jurusan,
                matched_jenjang=matched_jenjang,
                results=results,
                used_urls=used_urls,
            )
        return results

    def match_reserved_general(self, query_norm: str) -> list[RelatedPage]:
        results: list[RelatedPage] = []
        for key, url in self._reserved_data.items():
            if key == "jurusan":
                continue
            if not isinstance(key, str) or not isinstance(url, str):
                continue
            key_norm = self._normalize_text(key)
            if self.contains_phrase_or_typo(query_norm, key_norm):
                results.append(
                    RelatedPage(
                        title=key.title(),
                        tautan=url,
                        score=1.0,
                        labels=["ReservedIntent"],
                        snippet=f"Intent match: {key}",
                        matched_by="reserved",
                    )
                )
        return results

    def match_reserved(self, query: str) -> list[RelatedPage]:
        query_norm = self._normalize_text(query)
        if not query_norm:
            return []

        jurusan_results = self.match_reserved_jurusan(query_norm)
        if jurusan_results:
            return jurusan_results
        return self.match_reserved_general(query_norm)
