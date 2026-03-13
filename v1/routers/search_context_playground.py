from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends

from core.schemas.search import AdvancedSearchRequest
from core.services.search_service import SearchService, get_search_service

router = APIRouter(
    prefix="/search-context-playground", tags=["Search Context Playground"]
)


def _serialize_related_pages(pages: list) -> list[dict]:
    return [page.model_dump() for page in pages]


def _serialize_retrieved_nodes(nodes: list) -> list[dict]:
    return [asdict(node) for node in nodes]


@router.post("/raw")
def raw_context(
    payload: AdvancedSearchRequest,
    service: Annotated[SearchService, Depends(get_search_service)],
) -> dict:
    filters = service._parse_filters(
        labels=payload.labels,
        matched_by=payload.matched_by,
        min_score=payload.min_score,
        has_tautan=payload.has_tautan,
        jenjang=payload.jenjang,
        source=payload.source,
    )

    reserved_results = service._match_reserved(payload.query)

    query_embedding = service._get_embeddings().embed_query(payload.query)
    top_k_per_index = min(max(payload.top_k, 3), 10)
    keyword_limit = payload.top_k * 4

    vector_results = service.neo4j_service.vector_search(
        embedding=query_embedding,
        top_k_per_index=top_k_per_index,
    )
    keyword_results = service.neo4j_service.keyword_search(
        query_text=payload.query,
        limit=keyword_limit,
    )

    merged = service._merge_candidates(
        candidates=[*vector_results, *keyword_results],
        include_without_tautan=payload.include_without_tautan,
    )

    if reserved_results:
        combined = service._combine_reserved_and_hybrid(
            reserved=reserved_results,
            hybrid=merged,
        )
    else:
        combined = merged

    filtered = service._apply_filters(combined, filters)
    topk_limited = filtered[: payload.top_k]
    paginated = service._paginate_results(
        topk_limited,
        page=payload.page,
        limit=payload.limit,
    )

    return {
        "query": payload.query,
        "request": payload.model_dump(),
        "derived_limits": {
            "top_k_per_index": top_k_per_index,
            "keyword_limit": keyword_limit,
        },
        "stages": {
            "reserved_results": _serialize_related_pages(reserved_results),
            "vector_results": _serialize_retrieved_nodes(vector_results),
            "keyword_results": _serialize_retrieved_nodes(keyword_results),
            "merged_results": _serialize_related_pages(merged),
            "combined_results": _serialize_related_pages(combined),
            "filtered_results": _serialize_related_pages(filtered),
            "topk_limited_results": _serialize_related_pages(topk_limited),
            "paginated_results": _serialize_related_pages(paginated),
        },
        "counts": {
            "reserved": len(reserved_results),
            "vector": len(vector_results),
            "keyword": len(keyword_results),
            "merged": len(merged),
            "combined": len(combined),
            "filtered": len(filtered),
            "topk_limited": len(topk_limited),
            "paginated": len(paginated),
        },
    }
