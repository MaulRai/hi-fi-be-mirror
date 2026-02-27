import os
from collections import defaultdict

from langchain_huggingface import HuggingFaceEmbeddings

from core.database.neo4j_connection import get_neo4j_connection
from core.services.neo4j_service import Neo4jService, RetrievedNode
from core.schemas.search import RelatedPage, AdvancedSearchResponse


class SearchService:
    def __init__(self) -> None:
        model_name = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
        self.embeddings = HuggingFaceEmbeddings(model_name=model_name)
        self.neo4j_service = Neo4jService(get_neo4j_connection())

    @staticmethod
    def _normalize_snippet(text: str, max_len: int = 240) -> str:
        compact = " ".join(text.split())
        if len(compact) <= max_len:
            return compact
        return f"{compact[:max_len].rstrip()}..."

    def _merge_candidates(self, candidates: list[RetrievedNode], include_without_tautan: bool) -> list[RelatedPage]:
        by_key: dict[str, dict] = defaultdict(lambda: {
            "title": "",
            "tautan": "",
            "score": 0.0,
            "labels": set(),
            "snippet": "",
            "matched_by": set(),
        })

        for item in candidates:
            key = item.tautan.strip() or f"{item.title.lower()}|{'|'.join(item.labels)}"
            if not include_without_tautan and not item.tautan:
                continue

            row = by_key[key]
            row["title"] = row["title"] or item.title
            row["tautan"] = row["tautan"] or item.tautan
            row["score"] = max(row["score"], item.score)
            row["labels"].update(item.labels)
            row["snippet"] = row["snippet"] or self._normalize_snippet(item.snippet)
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

    def advanced_search(self, query: str, top_k: int = 5, include_without_tautan: bool = False) -> AdvancedSearchResponse:
        query_embedding = self.embeddings.embed_query(query)

        vector_results = self.neo4j_service.vector_search(
            embedding=query_embedding,
            top_k_per_index=min(max(top_k, 3), 10),
        )
        keyword_results = self.neo4j_service.keyword_search(query_text=query, limit=top_k * 4)

        merged = self._merge_candidates(
            candidates=[*vector_results, *keyword_results],
            include_without_tautan=include_without_tautan,
        )

        limited = merged[:top_k]
        return AdvancedSearchResponse(query=query, total=len(limited), results=limited)


_search_service: SearchService | None = None


def get_search_service() -> SearchService:
    global _search_service
    if _search_service is None:
        _search_service = SearchService()
    return _search_service
