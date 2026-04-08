import json
import logging
import os
import re
from collections import defaultdict
from pathlib import Path
from typing import Literal, cast
from urllib.parse import urlparse

from langchain_huggingface import HuggingFaceEmbeddings

from core.database.neo4j_connection import Neo4jConnection, get_neo4j_connection
from core.schemas.search import (
    AdvancedSearchResponse,
    RegularSearchResponse,
    RelatedPage,
)
from core.services.neo4j_service import Neo4jService, RetrievedNode
from core.services.search_module import (
    SearchAppendHelper,
    SearchFilterHelper,
    SearchFilters,
    SearchGetHelper,
    SearchMatchHelper,
    SearchNormalizeHelper,
    SearchScoringHelper,
)

logger = logging.getLogger(__name__)

MatchedByValue = Literal["vector", "keyword", "hybrid", "reserved", "keyword+vector"]


class SearchService:
    _JENJANG_ORDER = ["sarjana", "magister", "doktor"]
    _NUMERIC_CONTEXT_TERMS = {"semester", "term", "smt"}

    def __init__(self) -> None:
        self._embedding_model_name = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
        self._search_rag_source = os.getenv("SEARCH_RAG_SOURCE", "GRAPH").upper()
        self._embeddings: HuggingFaceEmbeddings | None = None
        # Create Neo4jService safely: if connection cannot be created (missing env),
        # fall back to a dummy connection that returns empty results. Tests often
        # instantiate SearchService without real env vars, so avoid raising.
        try:
            conn = get_neo4j_connection()
        except Exception as e:
            logger.warning(
                f"Neo4j connection not available at init: {e}. Using dummy connection."
            )

            class _DummyConn:
                def run_query(self, *_args, **_kwargs):
                    return []

            conn = cast(Neo4jConnection, _DummyConn())

        self.neo4j_service = Neo4jService(conn)
        self._reserved_data = self._load_json_context("reserved.json")
        self._common_aliases = self._load_json_context("common.json")

    def _is_chunks_mode(self) -> bool:
        return self._search_rag_source == "CHUNKS"

    def _build_get_helper(self) -> SearchGetHelper:
        return SearchGetHelper(
            common_aliases=getattr(self, "_common_aliases", {}),
            jenjang_order=self._JENJANG_ORDER,
            contains_phrase_or_typo=self._contains_phrase_or_typo,
            normalize_text=self._normalize_text,
        )

    def _build_append_helper(self) -> SearchAppendHelper:
        return SearchAppendHelper(jenjang_order=self._JENJANG_ORDER)

    def _build_match_helper(self) -> SearchMatchHelper:
        return SearchMatchHelper(
            reserved_data=getattr(self, "_reserved_data", {}),
            get_helper=self._build_get_helper(),
            append_helper=self._build_append_helper(),
            normalize_text=self._normalize_text,
        )

    @staticmethod
    def _normalize_chunk_score(raw_score: float) -> float:
        return SearchNormalizeHelper.normalize_chunk_score(raw_score)

    def _normalize_chunk_candidates(
        self, candidates: list[RetrievedNode]
    ) -> list[RetrievedNode]:
        return SearchNormalizeHelper.normalize_chunk_candidates(candidates)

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
        return SearchNormalizeHelper.normalize_text(text)

    @staticmethod
    def _strip_question_words(query: str) -> str:
        """Strip common question words to improve BM25 keyword matching."""
        question_words = {
            "apa",
            "apakah",
            "bagaimana",
            "cara",
            "kenapa",
            "mengapa",
            "siapa",
            "kapan",
            "dimana",
            "jalur",
        }
        words = query.strip().split()
        filtered = [w for w in words if w.lower() not in question_words]
        return " ".join(filtered) if filtered else query

    @staticmethod
    def _classify_query(query: str) -> str:
        """Classify query to determine if it should use KEYWORD, VECTOR or HYBRID search."""
        words = query.strip().split()
        question_words = {
            "apa",
            "bagaimana",
            "kenapa",
            "mengapa",
            "siapa",
            "kapan",
            "dimana",
            "jalur",
        }

        # Jika query panjang (>3 kata) atau mengandung kata tanya, rute ke HYBRID
        if len(words) > 3 or any(w.lower() in question_words for w in words):
            return "HYBRID"
        return "KEYWORD"

    @staticmethod
    def _build_strict_query(query: str) -> str:
        """Build a strict Lucene query (+word1 +word2)."""
        # Hapus karakter spesial dasar untuk menghindari bentrok Lucene syntax
        import re

        clean_text = re.sub(r"[^\w\s]", "", query).strip()
        words = clean_text.split()

        if not words:
            return query

        strict_words = [f"+{w}" for w in words]
        return " ".join(strict_words)

    @classmethod
    def _contains_phrase_or_typo(
        cls, query_norm: str, phrase_norm: str, threshold: float = 0.86
    ) -> bool:
        return SearchMatchHelper.contains_phrase_or_typo(
            query_norm=query_norm,
            phrase_norm=phrase_norm,
            threshold=threshold,
        )

    def _get_aliases_for_major(self, major: str) -> list[str]:
        return self._build_get_helper().get_aliases_for_major(major)

    def _get_matched_jenjang(self, query_norm: str) -> list[str]:
        return self._build_get_helper().get_matched_jenjang(query_norm)

    def _get_matched_majors(self, query_norm: str, jurusan: dict) -> list[str]:
        return self._build_get_helper().get_matched_majors(query_norm, jurusan)

    @staticmethod
    def _push_reserved_jurusan_result(
        results: list[RelatedPage],
        used_urls: set[str],
        jenjang_key: str,
        major_key: str,
        url: str,
        score: float,
    ) -> None:
        SearchAppendHelper.push_reserved_jurusan_result(
            results=results,
            used_urls=used_urls,
            jenjang_key=jenjang_key,
            major_key=major_key,
            url=url,
            score=score,
        )

    def _append_major_reserved_results(
        self,
        jurusan: dict,
        matched_majors: list[str],
        matched_jenjang: list[str],
        results: list[RelatedPage],
        used_urls: set[str],
    ) -> None:
        self._build_append_helper().append_major_reserved_results(
            jurusan=jurusan,
            matched_majors=matched_majors,
            matched_jenjang=matched_jenjang,
            results=results,
            used_urls=used_urls,
        )

    def _append_jenjang_reserved_results(
        self,
        jurusan: dict,
        matched_jenjang: list[str],
        results: list[RelatedPage],
        used_urls: set[str],
    ) -> None:
        self._build_append_helper().append_jenjang_reserved_results(
            jurusan=jurusan,
            matched_jenjang=matched_jenjang,
            results=results,
            used_urls=used_urls,
        )

    def _match_reserved_jurusan(self, query_norm: str) -> list[RelatedPage]:
        return self._build_match_helper().match_reserved_jurusan(query_norm)

    def _match_reserved_general(self, query_norm: str) -> list[RelatedPage]:
        return self._build_match_helper().match_reserved_general(query_norm)

    def _match_reserved(self, query: str) -> list[RelatedPage]:
        return self._build_match_helper().match_reserved(query)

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
        return SearchNormalizeHelper.normalize_snippet(text, max_len=max_len)

    @staticmethod
    def _extract_numeric_tokens(text_norm: str) -> set[str]:
        return set(re.findall(r"\b\d+\b", text_norm))

    @classmethod
    def _extract_numeric_phrases(cls, text_norm: str) -> set[str]:
        patterns = [rf"\b{term}\s+(\d+)\b" for term in cls._NUMERIC_CONTEXT_TERMS]
        phrases: set[str] = set()
        for pattern in patterns:
            for match in re.finditer(pattern, text_norm):
                phrases.add(match.group(0))
        return phrases

    def _is_numeric_candidate_compatible(
        self,
        *,
        text_norm: str,
        query_numbers: set[str],
        query_numeric_phrases: set[str],
    ) -> bool:
        return SearchFilterHelper.is_numeric_candidate_compatible(
            text_norm=text_norm,
            query_numbers=query_numbers,
            query_numeric_phrases=query_numeric_phrases,
            numeric_context_terms=self._NUMERIC_CONTEXT_TERMS,
        )

    def _filter_numeric_incompatible_candidates(
        self,
        candidates: list[RetrievedNode],
        query: str,
    ) -> list[RetrievedNode]:
        return SearchFilterHelper.filter_numeric_incompatible_candidates(
            candidates=candidates,
            query=query,
            normalize_text=self._normalize_text,
            numeric_context_terms=self._NUMERIC_CONTEXT_TERMS,
        )

    def _score_numeric_relevance(
        self,
        page: RelatedPage,
        query_numbers: set[str],
        query_numeric_phrases: set[str],
    ) -> float:
        return SearchScoringHelper.score_numeric_relevance(
            page=page,
            query_numbers=query_numbers,
            query_numeric_phrases=query_numeric_phrases,
            normalize_text=self._normalize_text,
            numeric_context_terms=self._NUMERIC_CONTEXT_TERMS,
        )

    def _rerank_pages_for_numeric_query(
        self, pages: list[RelatedPage], query: str
    ) -> list[RelatedPage]:
        return SearchScoringHelper.rerank_pages_for_numeric_query(
            pages=pages,
            query=query,
            normalize_text=self._normalize_text,
            numeric_context_terms=self._NUMERIC_CONTEXT_TERMS,
        )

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
        return SearchNormalizeHelper.normalize_filter_values(
            labels=labels,
            matched_by=matched_by,
            min_score=min_score,
            has_tautan=has_tautan,
            jenjang=jenjang,
            source=source,
        )

    @staticmethod
    def _normalize_labels_input(labels: list[str] | None) -> list[str] | None:
        return SearchNormalizeHelper.normalize_labels_input(labels)

    @staticmethod
    def _normalize_matched_by_input(matched_by: str | None) -> str | None:
        return SearchNormalizeHelper.normalize_matched_by_input(matched_by)

    @staticmethod
    def _normalize_source_input(source: str | None) -> str | None:
        return SearchNormalizeHelper.normalize_source_input(source)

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
        return SearchFilterHelper.parse_filters(
            labels=labels,
            matched_by=matched_by,
            min_score=min_score,
            has_tautan=has_tautan,
            jenjang=jenjang,
            source=source,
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
        return SearchFilterHelper.filter_by_labels(pages, labels)

    @staticmethod
    def _filter_by_matched_by(
        pages: list[RelatedPage], matched_by: str | None
    ) -> list[RelatedPage]:
        return SearchFilterHelper.filter_by_matched_by(pages, matched_by)

    @staticmethod
    def _filter_by_min_score(
        pages: list[RelatedPage], min_score: float | None
    ) -> list[RelatedPage]:
        return SearchFilterHelper.filter_by_min_score(pages, min_score)

    @staticmethod
    def _filter_by_has_tautan(
        pages: list[RelatedPage], has_tautan: bool | None
    ) -> list[RelatedPage]:
        return SearchFilterHelper.filter_by_has_tautan(pages, has_tautan)

    @staticmethod
    def _filter_by_jenjang_labels(
        pages: list[RelatedPage], jenjang_labels: set[str] | None
    ) -> list[RelatedPage]:
        return SearchFilterHelper.filter_by_jenjang_labels(pages, jenjang_labels)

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
        return SearchFilterHelper.paginate_results(items, page, limit)

    def _vector_search(
        self, query: str, top_k_vector: int, min_threshold: float
    ) -> list[RetrievedNode]:
        try:
            query_embedding = self._get_embeddings().embed_query(query)
        except Exception as e:
            logger.warning(f"Vector embedding failed: {e}")
            return []

        if self._is_chunks_mode():
            raw = self.neo4j_service.vector_search_chunks(
                embedding=query_embedding, top_k_per_index=top_k_vector
            )
        else:
            raw = self.neo4j_service.vector_search(
                embedding=query_embedding, top_k_per_index=top_k_vector
            )
        return [r for r in raw if r.score >= min_threshold]

    # Backwards-compatible wrappers expected by older tests
    def _run_vector_search(self, query: str, top_k_vector: int, min_threshold: float):
        return self._vector_search(query, top_k_vector, min_threshold)

    def _run_keyword_search(
        self,
        query: str,
        keyword_limit: int,
        vector_results: list[RetrievedNode],
        top_k_vector: int,
        vector_min_threshold: float,
    ):
        # maintain order of args used by legacy tests and call the new helper
        return self._keyword_search_with_fallback(
            query=query,
            keyword_limit=keyword_limit,
            top_k_vector=top_k_vector,
            vector_results=vector_results,
            vector_min_threshold=vector_min_threshold,
        )

    def _keyword_search_with_fallback(
        self,
        query: str,
        keyword_limit: int,
        top_k_vector: int,
        vector_results: list[RetrievedNode],
        vector_min_threshold: float,
        original_query: str | None = None,
    ) -> tuple[list[RetrievedNode], list[RetrievedNode]]:
        if original_query is None:
            original_query = query
        # Chunk mode supports stricter lucene-style search first
        if self._is_chunks_mode():
            strict_q = self._build_strict_query(query)
            raw_keyword = self.neo4j_service.keyword_search_chunks(
                query_text=strict_q, limit=keyword_limit
            )
            keyword_results = self._normalize_chunk_candidates(raw_keyword)

            if len(keyword_results) < 3:
                # Loosen to OR operator (default query)
                fallback_raw = self.neo4j_service.keyword_search_chunks(
                    query_text=query, limit=keyword_limit
                )
                keyword_results = self._normalize_chunk_candidates(fallback_raw)

                # Final fallback to vector if still too few and no vector results
                if len(keyword_results) < 3 and len(vector_results) == 0:
                    vector_results = self._run_vector_search(
                        original_query, top_k_vector, vector_min_threshold
                    )
        else:
            keyword_results = self.neo4j_service.keyword_search(
                query_text=query, limit=keyword_limit
            )
            if len(keyword_results) < 3 and len(vector_results) == 0:
                vector_results = self._run_vector_search(
                    original_query, top_k_vector, vector_min_threshold
                )

        return keyword_results, vector_results

    def _execute_adaptive_retrieval(
        self, query: str, top_k: int
    ) -> tuple[list[RetrievedNode], list[RetrievedNode]]:
        """Execute adaptive retrieval with simplified control flow.

        Strategy:
        1. Classify query (KEYWORD vs VECTOR/HYBRID)
        2. If VECTOR/HYBRID: try vector search.
        3. If KEYWORD/HYBRID: run keyword search with built-in fallbacks.
        Returns (vector_results, keyword_results)
        """
        strategy = self._classify_query(query)
        vector_results: list[RetrievedNode] = []
        keyword_results: list[RetrievedNode] = []

        top_k_vector = min(max(top_k, 3), 10)
        keyword_limit = top_k * 4
        VECTOR_MIN_THRESHOLD = 0.65

        if strategy in ["VECTOR", "HYBRID"]:
            vector_results = self._vector_search(
                query, top_k_vector, VECTOR_MIN_THRESHOLD
            )
            if len(vector_results) < 1 and strategy == "VECTOR":
                # fallback to keyword search when vectors are not confident
                strategy = "KEYWORD"

        if strategy in ["KEYWORD", "HYBRID"]:
            keyword_query = (
                self._strip_question_words(query) if strategy == "HYBRID" else query
            )
            keyword_results, vector_results = self._keyword_search_with_fallback(
                keyword_query,
                keyword_limit,
                top_k_vector,
                vector_results,
                VECTOR_MIN_THRESHOLD,
                original_query=query,
            )

        vector_results = self._filter_numeric_incompatible_candidates(
            vector_results, query
        )
        keyword_results = self._filter_numeric_incompatible_candidates(
            keyword_results, query
        )

        return vector_results, keyword_results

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

        # Menggunakan algoritma Adaptive Retrieval
        vector_results, keyword_results = self._execute_adaptive_retrieval(
            query=query, top_k=top_k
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

        # 3b. Re-rank numerik agar query seperti "semester 2" memprioritaskan term yang tepat.
        reranked = self._rerank_pages_for_numeric_query(filtered, query)

        # 4. top_k membatasi jumlah kandidat final terlebih dahulu.
        topk_limited = reranked[:top_k]

        # 5. Pagination window: `limit` adalah ukuran halaman API.
        paginated = self._paginate_results(topk_limited, page=page, limit=limit)

        return AdvancedSearchResponse(
            query=query,
            total=len(paginated),
            raw_total=len(filtered),
            results=paginated,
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
            combined = self._combine_reserved_and_hybrid(
                reserved=reserved_results,
                hybrid=merged,
            )
            reranked = self._rerank_pages_for_numeric_query(combined, query)
            limited = reranked[:top_k]
        else:
            reranked = self._rerank_pages_for_numeric_query(merged, query)
            limited = reranked[:top_k]

        return RegularSearchResponse(
            query=query, total=len(limited), raw_total=len(merged), results=limited
        )

    def warmup(self) -> None:
        """Eagerly load the embedding model to avoid first-request latency."""
        try:
            self._get_embeddings()
            logger.info("Model AI Embedding berhasil dimuat (Eager Loading).")
        except Exception as e:
            # Safe failure as per Acceptance Criteria [E]
            logger.warning(f"Gagal memuat model embedding saat startup: {str(e)}")

    def sync_layout_page(self, slug: str, title: str) -> None:
        """Syncs layout page data to Neo4j search context."""
        try:
            embedding = self._get_embeddings().embed_query(title)
            self.neo4j_service.upsert_layout_node(
                slug=slug, title=title, embedding=embedding
            )
            logger.info(f"Konteks layout '{slug}' berhasil disinkronkan ke Neo4j.")
        except Exception as e:
            logger.warning(f"Gagal sinkronisasi layout '{slug}' ke Neo4j: {str(e)}")


_search_service: SearchService | None = None


def get_search_service() -> SearchService:
    global _search_service
    if _search_service is None:
        _search_service = SearchService()
    return _search_service
