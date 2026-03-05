from fastapi import APIRouter, Depends

from core.schemas.search import (
    AdvancedSearchRequest,
    AdvancedSearchResponse,
    RegularSearchRequest,
    RegularSearchResponse,
)
from core.services.search_service import SearchService, get_search_service

router = APIRouter(prefix="/search", tags=["Advanced Search"])


@router.post("/advanced", response_model=AdvancedSearchResponse)
def advanced_search(
    payload: AdvancedSearchRequest,
    service: SearchService = Depends(get_search_service),
) -> AdvancedSearchResponse:
    return service.advanced_search(
        query=payload.query,
        top_k=payload.top_k,
        include_without_tautan=payload.include_without_tautan,
        labels=payload.labels,
        matched_by=payload.matched_by,
        min_score=payload.min_score,
        has_tautan=payload.has_tautan,
        jenjang=payload.jenjang,
        source=payload.source,
        page=payload.page,
        limit=payload.limit,
    )


@router.post("/regular", response_model=RegularSearchResponse)
def regular_search(
    payload: RegularSearchRequest,
    service: SearchService = Depends(get_search_service),
) -> RegularSearchResponse:
    return service.regular_search(
        query=payload.query,
        top_k=payload.top_k,
        include_without_tautan=payload.include_without_tautan,
    )
