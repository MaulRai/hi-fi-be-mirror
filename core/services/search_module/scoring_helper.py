import re
from collections.abc import Callable

from core.schemas.search import RelatedPage


class SearchScoringHelper:
    @staticmethod
    def _extract_numeric_tokens(text_norm: str) -> set[str]:
        return set(re.findall(r"\b\d+\b", text_norm))

    @classmethod
    def _extract_numeric_phrases(
        cls, text_norm: str, numeric_context_terms: set[str]
    ) -> set[str]:
        patterns = [rf"\b{term}\s+(\d+)\b" for term in numeric_context_terms]
        phrases: set[str] = set()
        for pattern in patterns:
            for match in re.finditer(pattern, text_norm):
                phrases.add(match.group(0))
        return phrases

    @staticmethod
    def score_numeric_relevance(
        *,
        page: RelatedPage,
        query_numbers: set[str],
        query_numeric_phrases: set[str],
        normalize_text: Callable[[str], str],
        numeric_context_terms: set[str],
    ) -> float:
        page_text = normalize_text(
            " ".join([page.title, page.snippet, " ".join(page.labels)])
        )

        page_numbers = SearchScoringHelper._extract_numeric_tokens(page_text)
        number_overlap = query_numbers.intersection(page_numbers)

        numeric_score = 0.0

        if number_overlap:
            numeric_score += 0.35 * len(number_overlap)
            if number_overlap == query_numbers:
                numeric_score += 0.2

        phrase_hits = 0
        for phrase in query_numeric_phrases:
            if phrase in page_text:
                phrase_hits += 1
        if phrase_hits > 0:
            numeric_score += 1.0 * phrase_hits

        if query_numeric_phrases and phrase_hits == 0:
            has_context_term = any(
                term in page_text.split() for term in numeric_context_terms
            )
            if has_context_term:
                numeric_score -= 0.25

        if page.matched_by == "reserved" and not number_overlap:
            numeric_score -= 1.0

        return numeric_score

    @classmethod
    def rerank_pages_for_numeric_query(
        cls,
        *,
        pages: list[RelatedPage],
        query: str,
        normalize_text: Callable[[str], str],
        numeric_context_terms: set[str],
    ) -> list[RelatedPage]:
        query_norm = normalize_text(query)
        query_numbers = cls._extract_numeric_tokens(query_norm)
        if not query_numbers:
            return pages

        query_numeric_phrases = cls._extract_numeric_phrases(
            query_norm, numeric_context_terms
        )
        rescored: list[tuple[float, float, float, int, RelatedPage]] = []

        for idx, page in enumerate(pages):
            numeric_bonus = cls.score_numeric_relevance(
                page=page,
                query_numbers=query_numbers,
                query_numeric_phrases=query_numeric_phrases,
                normalize_text=normalize_text,
                numeric_context_terms=numeric_context_terms,
            )
            effective_score = float(page.score) + numeric_bonus
            rescored.append(
                (effective_score, numeric_bonus, float(page.score), idx, page)
            )

        rescored.sort(key=lambda item: (-item[0], -item[1], -item[2], item[3]))
        return [item[4] for item in rescored]
