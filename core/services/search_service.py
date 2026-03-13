import json
import os
import re
from collections import defaultdict
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
from typing import Literal, cast
from urllib.parse import urlparse

from langchain_huggingface import HuggingFaceEmbeddings

from core.database.neo4j_connection import get_neo4j_connection
from core.schemas.search import (
    AdvancedSearchResponse,
    RegularSearchResponse,
    RelatedPage,
)
from core.services.neo4j_service import Neo4jService, RetrievedNode

MatchedByValue = Literal["vector", "keyword", "hybrid", "reserved", "keyword+vector"]


@dataclass(frozen=True)
class SearchFilters:
    labels: set[str] | None
    matched_by: str | None
    min_score: float | None
    has_tautan: bool | None
    jenjang_labels: set[str] | None
    source_host: str | None


class SearchService:
    _JENJANG_ORDER = ["sarjana", "magister", "doktor"]

    def __init__(self) -> None:
        self._embedding_model_name = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
        self._search_rag_source = os.getenv("SEARCH_RAG_SOURCE", "GRAPH").upper()
        self._embeddings: HuggingFaceEmbeddings | None = None
        self.neo4j_service = Neo4jService(get_neo4j_connection())
        self._reserved_data = self._load_json_context("reserved.json")
        self._common_aliases = self._load_json_context("common.json")

    def _is_chunks_mode(self) -> bool:
        return self._search_rag_source == "CHUNKS"

    @staticmethod
    def _normalize_chunk_score(raw_score: float) -> float:
        if raw_score <= 0:
            return 0.0
        return raw_score / (raw_score + 1.0)

    def _normalize_chunk_candidates(
        self, candidates: list[RetrievedNode]
    ) -> list[RetrievedNode]:
        normalized: list[RetrievedNode] = []
        for item in candidates:
            normalized.append(
                RetrievedNode(
                    title=item.title,
                    tautan=item.tautan,
                    snippet=item.snippet,
                    labels=item.labels,
                    score=self._normalize_chunk_score(item.score),
                    matched_by=item.matched_by,
                )
            )
        return normalized

    def _get_embeddings(self) -> HuggingFaceEmbeddings:
        if self._embeddings is None:
            self._embeddings = HuggingFaceEmbeddings(
                model_name=self._embedding_model_name
            )
        return self._embeddings

    @staticmethod
    def _load_json_context(filename: str) -> dict:
        context_dir = Path(__file__).resolve().parents[2] / "context"
        file_path = context_dir / filename
        try:
            with file_path.open("r", encoding="utf-8") as fp:
                data = json.load(fp)
                if isinstance(data, dict):
                    return data
                return {}
        except (json.JSONDecodeError, OSError):
            return {}

    @staticmethod
    def _normalize_text(text: str) -> str:
        normalized = re.sub(r"[^\w\s]", " ", text.lower())
        return " ".join(normalized.split())

    @classmethod
    def _contains_phrase_or_typo(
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

    def _get_aliases_for_major(self, major: str) -> list[str]:
        aliases_raw = self._common_aliases.get(major, [])
        aliases = [major]
        if isinstance(aliases_raw, list):
            aliases.extend(a for a in aliases_raw if isinstance(a, str) and a.strip())
        elif isinstance(aliases_raw, str) and aliases_raw.strip():
            aliases.append(aliases_raw)
        return aliases

    def _get_matched_jenjang(self, query_norm: str) -> list[str]:
        return [
            jenjang
            for jenjang in self._JENJANG_ORDER
            if self._contains_phrase_or_typo(query_norm, jenjang)
        ]

    def _get_matched_majors(self, query_norm: str, jurusan: dict) -> list[str]:
        matched_majors: list[str] = []
        majors_seen: set[str] = set()

        for jenjang_map in jurusan.values():
            if not isinstance(jenjang_map, dict):
                continue
            for major in jenjang_map.keys():
                if not isinstance(major, str) or major in majors_seen:
                    continue
                aliases = self._get_aliases_for_major(major)
                aliases_norm = [self._normalize_text(alias) for alias in aliases]
                if any(
                    self._contains_phrase_or_typo(query_norm, alias_norm)
                    for alias_norm in aliases_norm
                ):
                    matched_majors.append(major)
                    majors_seen.add(major)

        return matched_majors

    @staticmethod
    def _push_reserved_jurusan_result(
        results: list[RelatedPage],
        used_urls: set[str],
        jenjang_key: str,
        major_key: str,
        url: str,
        score: float,
    ) -> None:
        if not url or url in used_urls:
            return

        used_urls.add(url)
        results.append(
            RelatedPage(
                title=f"{jenjang_key.title()} {major_key.title()}",
                tautan=url,
                score=min(round(score, 4), 1.0),
                labels=["ReservedIntent", "Jurusan", jenjang_key.title()],
                snippet=f"Intent match: {jenjang_key} {major_key}",
                matched_by="reserved",
            )
        )

    def _append_major_reserved_results(
        self,
        jurusan: dict,
        matched_majors: list[str],
        matched_jenjang: list[str],
        results: list[RelatedPage],
        used_urls: set[str],
    ) -> None:
        jenjang_targets = matched_jenjang or self._JENJANG_ORDER
        for major in matched_majors:
            for idx, jenjang in enumerate(jenjang_targets):
                major_map = jurusan.get(jenjang, {})
                if not isinstance(major_map, dict):
                    continue
                url = major_map.get(major, "")
                self._push_reserved_jurusan_result(
                    results=results,
                    used_urls=used_urls,
                    jenjang_key=jenjang,
                    major_key=major,
                    url=url,
                    score=2.0 - (idx * 0.01),
                )

    def _append_jenjang_reserved_results(
        self,
        jurusan: dict,
        matched_jenjang: list[str],
        results: list[RelatedPage],
        used_urls: set[str],
    ) -> None:
        for jenjang in matched_jenjang:
            major_map = jurusan.get(jenjang, {})
            if not isinstance(major_map, dict):
                continue
            score = 1.98
            for major, url in major_map.items():
                if isinstance(major, str) and isinstance(url, str):
                    self._push_reserved_jurusan_result(
                        results=results,
                        used_urls=used_urls,
                        jenjang_key=jenjang,
                        major_key=major,
                        url=url,
                        score=score,
                    )
                    score -= 0.001

    def _match_reserved_jurusan(self, query_norm: str) -> list[RelatedPage]:
        jurusan = self._reserved_data.get("jurusan", {})
        if not isinstance(jurusan, dict):
            return []

        matched_jenjang = self._get_matched_jenjang(query_norm)
        matched_majors = self._get_matched_majors(query_norm, jurusan)

        results: list[RelatedPage] = []
        used_urls: set[str] = set()

        if matched_majors:
            self._append_major_reserved_results(
                jurusan=jurusan,
                matched_majors=matched_majors,
                matched_jenjang=matched_jenjang,
                results=results,
                used_urls=used_urls,
            )
            return results

        if matched_jenjang:
            self._append_jenjang_reserved_results(
                jurusan=jurusan,
                matched_jenjang=matched_jenjang,
                results=results,
                used_urls=used_urls,
            )
        return results

    def _match_reserved_general(self, query_norm: str) -> list[RelatedPage]:
        results: list[RelatedPage] = []
        for key, url in self._reserved_data.items():
            if key == "jurusan":
                continue
            if not isinstance(key, str) or not isinstance(url, str):
                continue
            key_norm = self._normalize_text(key)
            if self._contains_phrase_or_typo(query_norm, key_norm):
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

    def _match_reserved(self, query: str) -> list[RelatedPage]:
        query_norm = self._normalize_text(query)
        if not query_norm:
            return []
        jurusan_results = self._match_reserved_jurusan(query_norm)
        if jurusan_results:
            return jurusan_results
        return self._match_reserved_general(query_norm)

    def _combine_reserved_and_hybrid(
        self,
        reserved: list[RelatedPage],
        hybrid: list[RelatedPage],
        top_k: int | None = None,
    ) -> list[RelatedPage]:
        final_results: list[RelatedPage] = []
        seen: set[str] = set()

        def key_of(page: RelatedPage) -> str:
            return (
                page.tautan or ""
            ).strip() or f"{page.title.lower()}|{'|'.join(page.labels)}"

        for page in reserved:
            key = key_of(page)
            if key in seen:
                continue
            seen.add(key)
            final_results.append(page)
            if top_k is not None and len(final_results) >= top_k:
                return final_results

        for page in hybrid:
            key = key_of(page)
            if key in seen:
                continue
            seen.add(key)
            final_results.append(page)
            if top_k is not None and len(final_results) >= top_k:
                break

        return final_results

    @staticmethod
    def _normalize_snippet(text: str, max_len: int = 240) -> str:
        compact = " ".join(text.split())
        if len(compact) <= max_len:
            return compact
        return f"{compact[:max_len].rstrip()}..."

    def _merge_candidates(
        self, candidates: list[RetrievedNode], include_without_tautan: bool
    ) -> list[RelatedPage]:
        by_key: dict[str, dict] = defaultdict(
            lambda: {
                "title": "",
                "tautan": "",
                "score": 0.0,
                "labels": set(),
                "snippet": "",
                "matched_by": set(),
                "has_best": False,
            }
        )

        for item in candidates:
            key = item.tautan.strip() or f"{item.title.lower()}|{'|'.join(item.labels)}"
            if not include_without_tautan and not item.tautan:
                continue

            row = by_key[key]
            is_better = (not row["has_best"]) or (item.score > row["score"])
            if is_better:
                row["title"] = item.title
                row["tautan"] = item.tautan
                row["score"] = item.score
                row["labels"] = set(item.labels)
                row["snippet"] = self._normalize_snippet(item.snippet)
                row["has_best"] = True
            row["matched_by"].add(item.matched_by)

        _MATCHED_BY_ORDER = {"keyword": 0, "vector": 1}

        def _merged_matched_by(sources: set[str]) -> MatchedByValue:
            # Urutkan deterministik: keyword sebelum vector → "keyword+vector"
            ordered = sorted(sources, key=lambda s: _MATCHED_BY_ORDER.get(s, 99))
            return cast(MatchedByValue, "+".join(ordered))

        pages = [
            RelatedPage(
                title=value["title"],
                # Pertahankan "" agar filter has_tautan=False bisa mendeteksi
                tautan=value["tautan"] if value["tautan"] is not None else None,
                score=round(float(value["score"]), 4),
                labels=sorted(value["labels"]),
                snippet=value["snippet"],
                matched_by=_merged_matched_by(value["matched_by"]),
            )
            for value in by_key.values()
        ]

        pages.sort(key=lambda item: item.score, reverse=True)
        return pages

    @staticmethod
    def _normalize_filter_values(
        *,
        labels: list[str] | None,
        matched_by: str | None,
        min_score: float | None,
        has_tautan: bool | None,
        jenjang: str | None,
        source: str | None,
    ) -> dict:
        normalized_labels = SearchService._normalize_labels_input(labels)
        normalized_matched_by = SearchService._normalize_matched_by_input(matched_by)
        normalized_jenjang = jenjang.strip().lower() if jenjang else None
        normalized_source = SearchService._normalize_source_input(source)

        return {
            "labels": normalized_labels,
            "matched_by": normalized_matched_by,
            "min_score": min_score,
            "has_tautan": has_tautan,
            "jenjang": normalized_jenjang,
            "source": normalized_source,
        }

    @staticmethod
    def _normalize_labels_input(labels: list[str] | None) -> list[str] | None:
        if labels is None:
            return None

        cleaned_labels = []
        for label in labels:
            if not isinstance(label, str):
                continue
            trimmed = label.strip()
            if trimmed:
                cleaned_labels.append(trimmed)

        return cleaned_labels or None

    @staticmethod
    def _normalize_matched_by_input(matched_by: str | None) -> str | None:
        normalized_matched_by = matched_by.strip().lower() if matched_by else None
        if normalized_matched_by == "keyword+vector":
            normalized_matched_by = "hybrid"
        return normalized_matched_by

    @staticmethod
    def _normalize_source_input(source: str | None) -> str | None:
        if not source:
            return None

        source_candidate = source.strip().lower()
        if not source_candidate:
            return None

        parsed = urlparse(source_candidate)
        if parsed.scheme:
            return (parsed.hostname or "").lower() or None
        return source_candidate

    @staticmethod
    def _parse_filters(
        *,
        labels: list[str] | None,
        matched_by: str | None,
        min_score: float | None,
        has_tautan: bool | None,
        jenjang: str | None,
        source: str | None,
    ) -> SearchFilters:
        normalized = SearchService._normalize_filter_values(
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

    @staticmethod
    def _apply_filters(
        pages: list[RelatedPage], filters: SearchFilters
    ) -> list[RelatedPage]:
        result = SearchService._filter_by_labels(pages, filters.labels)
        result = SearchService._filter_by_matched_by(result, filters.matched_by)
        result = SearchService._filter_by_min_score(result, filters.min_score)
        result = SearchService._filter_by_has_tautan(result, filters.has_tautan)
        result = SearchService._filter_by_jenjang_labels(result, filters.jenjang_labels)
        result = SearchService._filter_by_source_host(result, filters.source_host)
        return result

    @staticmethod
    def _filter_by_labels(
        pages: list[RelatedPage], labels: set[str] | None
    ) -> list[RelatedPage]:
        if labels is None:
            return pages
        return [p for p in pages if labels.intersection(p.labels)]

    @staticmethod
    def _filter_by_matched_by(
        pages: list[RelatedPage], matched_by: str | None
    ) -> list[RelatedPage]:
        if matched_by is None:
            return pages
        if matched_by == "hybrid":
            return [p for p in pages if "+" in (p.matched_by or "")]
        return [p for p in pages if p.matched_by == matched_by]

    @staticmethod
    def _filter_by_min_score(
        pages: list[RelatedPage], min_score: float | None
    ) -> list[RelatedPage]:
        if min_score is None:
            return pages
        return [p for p in pages if p.score >= min_score]

    @staticmethod
    def _filter_by_has_tautan(
        pages: list[RelatedPage], has_tautan: bool | None
    ) -> list[RelatedPage]:
        if has_tautan is True:
            return [p for p in pages if p.tautan]
        if has_tautan is False:
            return [p for p in pages if not p.tautan]
        return pages

    @staticmethod
    def _filter_by_jenjang_labels(
        pages: list[RelatedPage], jenjang_labels: set[str] | None
    ) -> list[RelatedPage]:
        if jenjang_labels is None:
            return pages
        return [p for p in pages if jenjang_labels.intersection(set(p.labels or []))]

    @staticmethod
    def _matches_source_host(page: RelatedPage, source_host: str) -> bool:
        if not page.tautan:
            return False
        try:
            host = (urlparse(page.tautan).hostname or "").lower()
        except Exception:
            return False
        return host == source_host or host.endswith(f".{source_host}")

    @staticmethod
    def _filter_by_source_host(
        pages: list[RelatedPage], source_host: str | None
    ) -> list[RelatedPage]:
        if source_host is None:
            return pages
        return [p for p in pages if SearchService._matches_source_host(p, source_host)]

    @staticmethod
    def _paginate_results(
        items: list[RelatedPage], page: int, limit: int
    ) -> list[RelatedPage]:
        start = (page - 1) * limit
        end = start + limit
        return items[start:end]

    def advanced_search(
        self,
        query: str,
        top_k: int = 5,
        include_without_tautan: bool = False,
        labels: list[str] | None = None,
        matched_by: str | None = None,
        min_score: float | None = None,
        has_tautan: bool | None = None,
        jenjang: str | None = None,
        source: str | None = None,
        page: int = 1,
        limit: int = 10,
    ) -> AdvancedSearchResponse:
        filters = self._parse_filters(
            labels=labels,
            matched_by=matched_by,
            min_score=min_score,
            has_tautan=has_tautan,
            jenjang=jenjang,
            source=source,
        )

        reserved_results = self._match_reserved(query)

        if self._is_chunks_mode():
            query_embedding = self._get_embeddings().embed_query(query)
            vector_results = self.neo4j_service.vector_search_chunks(
                embedding=query_embedding,
                top_k_per_index=min(max(top_k, 3), 10),
            )
            raw_keyword_results = self.neo4j_service.keyword_search_chunks(
                query_text=query, limit=top_k * 4
            )
            keyword_results = self._normalize_chunk_candidates(raw_keyword_results)
        else:
            query_embedding = self._get_embeddings().embed_query(query)
            vector_results = self.neo4j_service.vector_search(
                embedding=query_embedding,
                top_k_per_index=min(max(top_k, 3), 10),
            )
            keyword_results = self.neo4j_service.keyword_search(
                query_text=query, limit=top_k * 4
            )

        # 1. Merge candidates → satu list RelatedPage terdedup, sorted by score
        merged = self._merge_candidates(
            candidates=[*vector_results, *keyword_results],
            include_without_tautan=include_without_tautan,
        )

        # 2. Combine reserved (priority) + hybrid
        if reserved_results:
            combined = self._combine_reserved_and_hybrid(
                reserved=reserved_results,
                hybrid=merged,
            )
        else:
            combined = merged

        # 3. Apply filters post-merge
        filtered = self._apply_filters(combined, filters)

        # 4. top_k membatasi jumlah kandidat final terlebih dahulu.
        topk_limited = filtered[:top_k]

        # 5. Pagination window: `limit` adalah ukuran halaman API.
        paginated = self._paginate_results(topk_limited, page=page, limit=limit)

        return AdvancedSearchResponse(
            query=query, total=len(paginated), results=paginated
        )

    def regular_search(
        self, query: str, top_k: int = 5, include_without_tautan: bool = False
    ) -> RegularSearchResponse:
        reserved_results = self._match_reserved(query)
        if self._is_chunks_mode():
            raw_keyword_results = self.neo4j_service.keyword_search_chunks(
                query_text=query, limit=top_k * 4
            )
            keyword_results = self._normalize_chunk_candidates(raw_keyword_results)
        else:
            keyword_results = self.neo4j_service.keyword_search(
                query_text=query, limit=top_k * 4
            )
        merged = self._merge_candidates(
            candidates=keyword_results,
            include_without_tautan=include_without_tautan,
        )

        if reserved_results:
            limited = self._combine_reserved_and_hybrid(
                reserved=reserved_results,
                hybrid=merged,
                top_k=top_k,
            )
        else:
            limited = merged[:top_k]

        return RegularSearchResponse(query=query, total=len(limited), results=limited)


_search_service: SearchService | None = None


def get_search_service() -> SearchService:
    global _search_service
    if _search_service is None:
        _search_service = SearchService()
    return _search_service
