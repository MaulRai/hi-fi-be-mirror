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
