import os
import json
import re
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

from langchain_huggingface import HuggingFaceEmbeddings

from core.database.neo4j_connection import get_neo4j_connection
from core.services.neo4j_service import Neo4jService, RetrievedNode
from core.schemas.search import RelatedPage, AdvancedSearchResponse, RegularSearchResponse


class SearchService:
    _JENJANG_ORDER = ["sarjana", "magister", "doktor"]

    def __init__(self) -> None:
        self._embedding_model_name = os.getenv("EMBEDDING_MODEL", 
                                               "all-MiniLM-L6-v2")
        self._embeddings: HuggingFaceEmbeddings | None = None
        self.neo4j_service = Neo4jService(get_neo4j_connection())
        self._reserved_data = self._load_json_context("reserved.json")
        self._common_aliases = self._load_json_context("common.json")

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
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return {}

    @staticmethod
    def _normalize_text(text: str) -> str:
        normalized = re.sub(r"[^\w\s]", " ", text.lower())
        return " ".join(normalized.split())

    @classmethod
    def _contains_phrase_or_typo(
        cls, query_norm: str, 
        phrase_norm: str, 
        threshold: float = 0.86) -> bool:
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

    def _match_reserved_jurusan(self, query_norm: str) -> list[RelatedPage]:
        jurusan = self._reserved_data.get("jurusan", {})
        if not isinstance(jurusan, dict):
            return []

        matched_jenjang = [
            jenjang
            for jenjang in self._JENJANG_ORDER
            if self._contains_phrase_or_typo(query_norm, jenjang)
        ]

        matched_majors: list[str] = []
        majors_seen: set[str] = set()
        for jenjang_map in jurusan.values():
            if not isinstance(jenjang_map, dict):
                continue
            for major in jenjang_map.keys():
                if not isinstance(major, str):
                    continue
                if major in majors_seen:
                    continue
                aliases = self._get_aliases_for_major(major)
                aliases_norm = [self._normalize_text(alias) for alias in aliases]
                if any(self._contains_phrase_or_typo(query_norm, alias_norm) 
                       for alias_norm in aliases_norm):
                    matched_majors.append(major)
                    majors_seen.add(major)

        results: list[RelatedPage] = []
        used_urls: set[str] = set()

        def push_result(jenjang_key: str, 
                        major_key: str, 
                        url: str, 
                        score: float) -> None:
            if not url or url in used_urls:
                return
            used_urls.add(url)
            results.append(
                RelatedPage(
                    title=f"{jenjang_key.title()} {major_key.title()}",
                    tautan=url,
                    score=round(score, 4),
                    labels=["ReservedIntent", "Jurusan", jenjang_key.title()],
                    snippet=f"Intent match: {jenjang_key} {major_key}",
                    matched_by="reserved",
                )
            )

        if matched_majors:
            for major in matched_majors:
                if matched_jenjang:
                    for idx, jenjang in enumerate(matched_jenjang):
                        major_map = jurusan.get(jenjang, {})
                        if isinstance(major_map, dict):
                            url = major_map.get(major, "")
                            push_result(jenjang, major, url, 2.0 - (idx * 0.01))
                else:
                    for idx, jenjang in enumerate(self._JENJANG_ORDER):
                        major_map = jurusan.get(jenjang, {})
                        if isinstance(major_map, dict):
                            url = major_map.get(major, "")
                            push_result(jenjang, major, url, 2.0 - (idx * 0.01))
            return results

        if matched_jenjang:
            for jenjang in matched_jenjang:
                major_map = jurusan.get(jenjang, {})
                if not isinstance(major_map, dict):
                    continue
                score = 1.98
                for major, url in major_map.items():
                    if isinstance(major, str) and isinstance(url, str):
                        push_result(jenjang, major, url, score)
                        score -= 0.001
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
                        score=1.95,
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
        top_k: int,
    ) -> list[RelatedPage]:
        final_results: list[RelatedPage] = []
        seen: set[str] = set()

        def key_of(page: RelatedPage) -> str:
            return (page.tautan or "").strip() \
                or f"{page.title.lower()}|{'|'.join(page.labels)}"

        for page in reserved:
            key = key_of(page)
            if key in seen:
                continue
            seen.add(key)
            final_results.append(page)
            if len(final_results) >= top_k:
                return final_results

        for page in hybrid:
            key = key_of(page)
            if key in seen:
                continue
            seen.add(key)
            final_results.append(page)
            if len(final_results) >= top_k:
                break

        return final_results

    @staticmethod
    def _normalize_snippet(text: str, max_len: int = 240) -> str:
        compact = " ".join(text.split())
        if len(compact) <= max_len:
            return compact
        return f"{compact[:max_len].rstrip()}..."

    def _merge_candidates(self, 
                          candidates: list[RetrievedNode], 
                          include_without_tautan: bool) -> list[RelatedPage]:
        by_key: dict[str, dict] = defaultdict(lambda: {
            "title": "",
            "tautan": "",
            "score": 0.0,
            "labels": set(),
            "snippet": "",
            "matched_by": set(),
        })

        for item in candidates:
            key = item.tautan.strip() or \
                f"{item.title.lower()}|{'|'.join(item.labels)}"
            if not include_without_tautan and not item.tautan:
                continue

            row = by_key[key]
            row["title"] = row["title"] or item.title
            row["tautan"] = row["tautan"] or item.tautan
            row["score"] = max(row["score"], item.score)
            row["labels"].update(item.labels)
            row["snippet"] = row["snippet"] or \
                self._normalize_snippet(item.snippet)
            row["matched_by"].add(item.matched_by)

        pages = [
            RelatedPage(
                title=value["title"],
                tautan=value["tautan"] or None,
                score=round(float(value["score"]), 4),
                labels=sorted(value["labels"]),
                snippet=value["snippet"],
                matched_by="+".join(sorted(value["matched_by"])),
            )
            for value in by_key.values()
        ]

        pages.sort(key=lambda item: item.score, reverse=True)
        return pages

    def advanced_search(self, 
                        query: str, 
                        top_k: int = 5, 
                        include_without_tautan: bool = False) \
                            -> AdvancedSearchResponse:
        reserved_results = self._match_reserved(query)

        query_embedding = self._get_embeddings().embed_query(query)

        vector_results = self.neo4j_service.vector_search(
            embedding=query_embedding,
            top_k_per_index=min(max(top_k, 3), 10),
        )
        keyword_results = self.neo4j_service.keyword_search(
            query_text=query, 
            limit=top_k * 4
        )

        merged = self._merge_candidates(
            candidates=[*vector_results, *keyword_results],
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
        return AdvancedSearchResponse(query=query, total=len(limited), results=limited)

    def regular_search(self, 
                       query: str, 
                       top_k: int = 5, 
                       include_without_tautan: bool = False) -> RegularSearchResponse:
        reserved_results = self._match_reserved(query)

        keyword_results = self.neo4j_service.keyword_search(
            query_text=query, 
            limit=top_k * 4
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
