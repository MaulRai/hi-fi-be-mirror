import re
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlparse

from core.schemas.search import RelatedPage
from core.services.neo4j_service import RetrievedNode
from core.services.search_module.normalize_helper import SearchNormalizeHelper


@dataclass(frozen=True)
class SearchFilters:
    labels: set[str] | None
    matched_by: str | None
    min_score: float | None
    has_tautan: bool | None
    jenjang_labels: set[str] | None
    source_host: str | None


class SearchFilterHelper:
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
    def is_numeric_candidate_compatible(
        *,
        text_norm: str,
        query_numbers: set[str],
        query_numeric_phrases: set[str],
        numeric_context_terms: set[str],
    ) -> bool:
        if not query_numbers:
            return True

        candidate_numbers = SearchFilterHelper._extract_numeric_tokens(text_norm)
        has_context_term = any(
            term in text_norm.split() for term in numeric_context_terms
        )

        if candidate_numbers and query_numbers.isdisjoint(candidate_numbers):
            if not (query_numeric_phrases and not has_context_term):
                return False

        if query_numeric_phrases:
            if has_context_term and not any(
                phrase in text_norm for phrase in query_numeric_phrases
            ):
                return False

        return True

    @classmethod
    def filter_numeric_incompatible_candidates(
        cls,
        *,
        candidates: list[RetrievedNode],
        query: str,
        normalize_text: Callable[[str], str],
        numeric_context_terms: set[str],
    ) -> list[RetrievedNode]:
        query_norm = normalize_text(query)
        query_numbers = cls._extract_numeric_tokens(query_norm)
        if not query_numbers:
            return candidates

        query_numeric_phrases = cls._extract_numeric_phrases(
            query_norm, numeric_context_terms
        )
        filtered: list[RetrievedNode] = []

        for item in candidates:
            text_norm = normalize_text(
                " ".join([item.title, item.snippet, " ".join(item.labels)])
            )
            if cls.is_numeric_candidate_compatible(
                text_norm=text_norm,
                query_numbers=query_numbers,
                query_numeric_phrases=query_numeric_phrases,
                numeric_context_terms=numeric_context_terms,
            ):
                filtered.append(item)

        return filtered

    @classmethod
    def parse_filters(
        cls,
        *,
        labels: list[str] | None,
        matched_by: str | None,
        min_score: float | None,
        has_tautan: bool | None,
        jenjang: str | None,
        source: str | None,
    ) -> SearchFilters:
        normalized = SearchNormalizeHelper.normalize_filter_values(
            labels=labels,
            matched_by=matched_by,
            min_score=min_score,
            has_tautan=has_tautan,
            jenjang=jenjang,
            source=source,
        )

        jenjang_labels = None
        if normalized["jenjang"] is not None:
            jenjang_map = {
                "s1": {"S1", "Sarjana"},
                "sarjana": {"S1", "Sarjana"},
                "s2": {"S2", "Magister"},
                "magister": {"S2", "Magister"},
                "s3": {"S3", "Doktor"},
                "doktor": {"S3", "Doktor"},
            }
            jenjang_labels = jenjang_map.get(
                normalized["jenjang"], {normalized["jenjang"].upper()}
            )

        return SearchFilters(
            labels=set(normalized["labels"])
            if normalized["labels"] is not None
            else None,
            matched_by=normalized["matched_by"],
            min_score=normalized["min_score"],
            has_tautan=normalized["has_tautan"],
            jenjang_labels=jenjang_labels,
            source_host=normalized["source"],
        )

    @classmethod
    def apply_filters(
        cls, pages: list[RelatedPage], filters: SearchFilters
    ) -> list[RelatedPage]:
        result = cls.filter_by_labels(pages, filters.labels)
        result = cls.filter_by_matched_by(result, filters.matched_by)
        result = cls.filter_by_min_score(result, filters.min_score)
        result = cls.filter_by_has_tautan(result, filters.has_tautan)
        result = cls.filter_by_jenjang_labels(result, filters.jenjang_labels)
        result = cls.filter_by_source_host(result, filters.source_host)
        return result

    @staticmethod
    def filter_by_labels(
        pages: list[RelatedPage], labels: set[str] | None
    ) -> list[RelatedPage]:
        if labels is None:
            return pages
        return [p for p in pages if labels.intersection(p.labels)]

    @staticmethod
    def filter_by_matched_by(
        pages: list[RelatedPage], matched_by: str | None
    ) -> list[RelatedPage]:
        if matched_by is None:
            return pages
        if matched_by == "hybrid":
            return [p for p in pages if "+" in (p.matched_by or "")]
        return [p for p in pages if p.matched_by == matched_by]

    @staticmethod
    def filter_by_min_score(
        pages: list[RelatedPage], min_score: float | None
    ) -> list[RelatedPage]:
        if min_score is None:
            return pages
        return [p for p in pages if p.score >= min_score]

    @staticmethod
    def filter_by_has_tautan(
        pages: list[RelatedPage], has_tautan: bool | None
    ) -> list[RelatedPage]:
        if has_tautan is True:
            return [p for p in pages if p.tautan]
        if has_tautan is False:
            return [p for p in pages if not p.tautan]
        return pages

    @staticmethod
    def filter_by_jenjang_labels(
        pages: list[RelatedPage], jenjang_labels: set[str] | None
    ) -> list[RelatedPage]:
        if jenjang_labels is None:
            return pages
        return [p for p in pages if jenjang_labels.intersection(set(p.labels or []))]

    @staticmethod
    def matches_source_host(page: RelatedPage, source_host: str) -> bool:
        if not page.tautan:
            return False
        try:
            host = (urlparse(page.tautan).hostname or "").lower()
        except Exception:
            return False
        return host == source_host or host.endswith(f".{source_host}")

    @classmethod
    def filter_by_source_host(
        cls, pages: list[RelatedPage], source_host: str | None
    ) -> list[RelatedPage]:
        if source_host is None:
            return pages
        return [p for p in pages if cls.matches_source_host(p, source_host)]

    @staticmethod
    def paginate_results(
        items: list[RelatedPage], page: int, limit: int
    ) -> list[RelatedPage]:
        start = (page - 1) * limit
        end = start + limit
        return items[start:end]
