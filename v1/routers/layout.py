from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from core.middleware.admin_auth import verify_admin
from core.schemas.layout import PageCreate, PageResponse
from core.services.layout_service import LayoutService, get_layout_service

router = APIRouter(prefix="/v1/layout", tags=["Universal Layout Management"])


@router.post("/page", dependencies=[Depends(verify_admin)])
def create_layout_page(
    payload: PageCreate,
    service: Annotated[LayoutService, Depends(get_layout_service)],
) -> PageResponse:
    """Creates or updates a page with sorting validation and search indexing."""
    try:
        return service.create_layout_page(payload)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e


@router.get("/page/{slug}")
def get_layout_page(
    slug: str,
    service: Annotated[LayoutService, Depends(get_layout_service)],
) -> PageResponse:
    """Fetches a layout page by slug, only including active sections."""
    page = service.get_layout_page(slug)
    if not page:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Page dengan slug '{slug}' tidak ditemukan.",
        )
    return page


@router.delete(
    "/page/{slug}", status_code=status.HTTP_200_OK, dependencies=[Depends(verify_admin)]
)
def delete_layout_page(
    slug: str,
    service: Annotated[LayoutService, Depends(get_layout_service)],
):
    """Deletes a layout page and its children."""
    success = service.delete_layout_page(slug)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Gagal menghapus page '{slug}' atau page tidak ditemukan.",
        )
    return {"message": "Page berhasil dihapus"}
