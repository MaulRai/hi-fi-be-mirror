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

    @staticmethod
    def _consume_phrase_tokens(
        tokens: list[str], phrase: str, consumed: list[bool]
    ) -> None:
        phrase_tokens = phrase.split()
        if not phrase_tokens:
            return

        window = len(phrase_tokens)
        for idx in range(len(tokens) - window + 1):
            if tokens[idx : idx + window] == phrase_tokens:
                for i in range(idx, idx + window):
                    consumed[i] = True

    def _is_simple_reserved_jurusan_query(
        self,
        query_norm: str,
        matched_jenjang: list[str],
        matched_majors: list[str],
    ) -> bool:
        tokens = query_norm.split()
        if not tokens:
            return False

        allowed_phrases: set[str] = {
            "jurusan",
            "prodi",
            "program",
            "studi",
            "program studi",
        }

        for jenjang in matched_jenjang:
            allowed_phrases.add(self._normalize_text(jenjang))

        for major in matched_majors:
            for alias in self._get_helper.get_aliases_for_major(major):
                alias_norm = self._normalize_text(alias)
                if alias_norm:
                    allowed_phrases.add(alias_norm)

        consumed = [False] * len(tokens)
        for phrase in sorted(
            allowed_phrases, key=lambda item: len(item.split()), reverse=True
        ):
            self._consume_phrase_tokens(tokens, phrase, consumed)

        return all(consumed)

    def match_reserved_jurusan(self, query_norm: str) -> list[RelatedPage]:
        jurusan = self._reserved_data.get("jurusan", {})
        if not isinstance(jurusan, dict):
            return []

        matched_jenjang = self._get_helper.get_matched_jenjang(query_norm)
        matched_majors = self._get_helper.get_matched_majors(query_norm, jurusan)

        if (
            matched_majors or matched_jenjang
        ) and not self._is_simple_reserved_jurusan_query(
            query_norm=query_norm,
            matched_jenjang=matched_jenjang,
            matched_majors=matched_majors,
        ):
            return []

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
                        snippet=f"Halaman resmi untuk informasi mengenai {key.title()}.",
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
