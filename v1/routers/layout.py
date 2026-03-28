from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from core.schemas.layout import PageCreate, PageResponse
from core.services.layout_service import LayoutService, get_layout_service

router = APIRouter(prefix="/api/v1/layout", tags=["Universal Layout Management"])


@router.post("/page")
def create_layout_page(
    payload: PageCreate,
    service: Annotated[LayoutService, Depends(get_layout_service)],
) -> PageResponse:
    """Creates or updates a page with sorting validation and search indexing."""
    raise NotImplementedError()


@router.get("/page/{slug}")
def get_layout_page(
    slug: str,
    service: Annotated[LayoutService, Depends(get_layout_service)],
) -> PageResponse:
    """Fetches a layout page by slug, only including active sections."""
    raise NotImplementedError()


@router.delete("/page/{slug}", status_code=status.HTTP_200_OK)
def delete_layout_page(
    slug: str,
    service: Annotated[LayoutService, Depends(get_layout_service)],
):
    """Deletes a layout page and its children."""
    raise NotImplementedError()
