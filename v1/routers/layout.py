from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from core.middleware.admin_auth import verify_admin
from core.schemas.layout import (
    ArticleSection,
    BannerSection,
    ItemCreate,
    ItemResponse,
    MultiItemSection,
    PageCreate,
    PageResponse,
    SectionType,
    SnippetSection,
)
from core.services.layout_service import LayoutService, get_layout_service

router = APIRouter(prefix="/content", tags=["Universal Content Management"])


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


@router.get("/page")
def list_layout_pages(
    service: Annotated[LayoutService, Depends(get_layout_service)],
) -> list[PageResponse]:
    """List all pages (slug, title, metadata)."""
    return service.list_pages()


@router.post(
    "/page/{slug:path}/section/multi-item", dependencies=[Depends(verify_admin)]
)
def create_multi_item_section(
    slug: str,
    payload: MultiItemSection,
    service: Annotated[LayoutService, Depends(get_layout_service)],
) -> MultiItemSection:
    """Menambahkan MultiItemSection baru beserta konfigurasi field ke sebuah Page."""
    try:
        section = service.create_section(page_slug=slug, section_data=payload)
        if not isinstance(section, MultiItemSection):
            raise TypeError("Expected MultiItemSection, got different type")
        return section
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e


@router.post("/page/{slug:path}/section/banner", dependencies=[Depends(verify_admin)])
def create_banner_section(
    slug: str,
    payload: BannerSection,
    service: Annotated[LayoutService, Depends(get_layout_service)],
) -> BannerSection:
    """Menambahkan BannerSection baru ke sebuah Page."""
    try:
        section = service.create_section(page_slug=slug, section_data=payload)
        if not isinstance(section, BannerSection):
            raise TypeError("Expected BannerSection, got different type")
        return section
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e


@router.post("/page/{slug:path}/section/article", dependencies=[Depends(verify_admin)])
def create_article_section(
    slug: str,
    payload: ArticleSection,
    service: Annotated[LayoutService, Depends(get_layout_service)],
) -> ArticleSection:
    """Menambahkan ArticleSection baru ke sebuah Page."""
    try:
        section = service.create_section(page_slug=slug, section_data=payload)
        if not isinstance(section, ArticleSection):
            raise TypeError("Expected ArticleSection, got different type")
        return section
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e


@router.post("/page/{slug:path}/section/snippet", dependencies=[Depends(verify_admin)])
def create_snippet_section(
    slug: str,
    payload: SnippetSection,
    service: Annotated[LayoutService, Depends(get_layout_service)],
) -> SnippetSection:
    """Menambahkan SnippetSection baru ke sebuah Page."""
    try:
        section = service.create_section(page_slug=slug, section_data=payload)
        if not isinstance(section, SnippetSection):
            raise TypeError("Expected SnippetSection, got different type")
        return section
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e


@router.get("/page/{slug:path}/section")
def list_page_sections(
    slug: str,
    service: Annotated[LayoutService, Depends(get_layout_service)],
) -> list[SectionType]:
    """Mendapatkan daftar seluruh Section aktif pada sebuah Page."""
    try:
        return service.list_page_sections(page_slug=slug)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e


@router.get("/page/{slug:path}/section/{section_id}")
def get_page_section(
    slug: str,
    section_id: str,
    service: Annotated[LayoutService, Depends(get_layout_service)],
) -> SectionType:
    """Mendapatkan detail Section beserta konfigurasi field nya."""
    section = service.get_section(page_slug=slug, section_id=section_id)
    if not section:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Section tidak ditemukan.",
        )
    return section


@router.delete(
    "/page/{slug:path}/section/{section_id}",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_admin)],
)
def delete_page_section(
    slug: str,
    section_id: str,
    service: Annotated[LayoutService, Depends(get_layout_service)],
):
    """Mengahapus MultiItemSection spesifik dari sebuah Page."""
    success = service.delete_section(page_slug=slug, section_id=section_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Gagal menghapus section atau section tidak ditemukan.",
        )
    return {"message": "Section berhasil dihapus"}


@router.post(
    "/page/{slug:path}/section/{section_id}/item", dependencies=[Depends(verify_admin)]
)
def create_section_item(
    slug: str,
    section_id: str,
    payload: ItemCreate,
    service: Annotated[LayoutService, Depends(get_layout_service)],
) -> ItemResponse:
    """Menambahkan Item baru ke sebuah Section."""
    try:
        return service.create_item(
            page_slug=slug, section_id=section_id, item_data=payload
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e


@router.get("/page/{slug:path}/section/{section_id}/item")
def list_section_items(
    slug: str,
    section_id: str,
    service: Annotated[LayoutService, Depends(get_layout_service)],
) -> list[ItemResponse]:
    """Mendapatkan daftar Item pada sebuah Section."""
    try:
        return service.list_items(page_slug=slug, section_id=section_id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e


@router.get("/page/{slug:path}/section/{section_id}/item/{item_id}")
def get_section_item(
    slug: str,
    section_id: str,
    item_id: str,
    service: Annotated[LayoutService, Depends(get_layout_service)],
) -> ItemResponse:
    """Mendapatkan detail Item pada sebuah Section."""
    item = service.get_item(page_slug=slug, section_id=section_id, item_id=item_id)
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Item tidak ditemukan.",
        )
    return item


@router.delete(
    "/page/{slug:path}/section/{section_id}/item/{item_id}",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_admin)],
)
def delete_section_item(
    slug: str,
    section_id: str,
    item_id: str,
    service: Annotated[LayoutService, Depends(get_layout_service)],
):
    """Menghapus Item spesifik dari sebuah Section."""
    try:
        success = service.delete_item(
            page_slug=slug, section_id=section_id, item_id=item_id
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Gagal menghapus item atau item tidak ditemukan.",
        )
    return {"message": "Item berhasil dihapus"}


@router.get("/page/{slug:path}")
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
    "/page/{slug:path}",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_admin)],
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
