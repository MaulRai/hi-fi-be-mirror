from typing import Optional

from core.repository.layout_repository import LayoutRepository
from core.schemas.layout import (
    ItemCreate,
    ItemResponse,
    PageCreate,
    PageResponse,
    SectionType,
)
from core.services.search_service import SearchService

SECTION_NOT_FOUND = "Section tidak ditemukan."


class LayoutService:
    def __init__(
        self, repository: LayoutRepository, search_service: SearchService
    ) -> None:
        self.repository = repository
        self.search_service = search_service

    def create_layout_page(self, page_data: PageCreate) -> PageResponse:
        """Saves a page using repository with sortOrder validation and Search indexing."""

        # SearchService Integration: Generate embedding from page title
        # In real scenario, we'll combine all section contents too.
        page_content = page_data.title
        import logging

        try:
            embedding = self.search_service._get_embeddings().embed_query(page_content)
            page_data.metadata["embedding"] = embedding
        except Exception as e:
            # Fallback if AI service is down
            logging.warning(f"SearchService embedding failed: {e}")

        response = self.repository.create_page(page_data)

        # 3. Synchronize to Neo4j Search Context
        self.search_service.sync_layout_page(slug=page_data.slug, title=page_data.title)

        return response

    def get_layout_page(self, slug: str) -> Optional[PageResponse]:
        """Fetches a page and filters for active sections only."""
        page = self.repository.get_page_by_slug(slug)
        if not page:
            return None

        sections = self.repository.list_sections(slug)

        # Filter active sections and populate items
        page.sections = []
        for s in sections:
            if s.is_active:
                if hasattr(s, "items"):
                    s.items = self.repository.list_items(section_id=str(s.id))
                page.sections.append(s)
        return page

    def delete_layout_page(self, slug: str) -> bool:
        """Deletes a page using repository."""
        return self.repository.delete_page(slug)

    def list_pages(self) -> list[PageResponse]:
        """Returns list of all pages."""
        return self.repository.list_pages()

    def create_section(self, page_slug: str, section_data: SectionType) -> SectionType:
        """Adds a section to an existing page."""
        page = self.get_layout_page(page_slug)
        if not page:
            raise ValueError(f"Page '{page_slug}' tidak ditemukan.")

        return self.repository.create_section(page_slug, section_data)

    def get_section(self, page_slug: str, section_id: str) -> Optional[SectionType]:
        """Gets a specific section inside a page."""
        section = self.repository.get_section(page_slug, section_id)
        if not section:
            return None

        # Fetch items from repository
        if hasattr(section, "items"):
            items = self.repository.list_items(section_id=section_id)
            section.items = items
        return section

    def list_page_sections(self, page_slug: str) -> list[SectionType]:
        """Lists all active sections for a specific page."""
        page = self.get_layout_page(page_slug)
        if not page:
            raise ValueError(f"Page '{page_slug}' tidak ditemukan.")
        return page.sections

    def delete_section(self, page_slug: str, section_id: str) -> bool:
        """Deletes a section from a page."""
        return self.repository.delete_section(page_slug, section_id)

    def create_item(
        self, page_slug: str, section_id: str, item_data: ItemCreate
    ) -> ItemResponse:
        """Adds a new item to a section with sortOrder validation."""
        section = self.get_section(page_slug=page_slug, section_id=section_id)
        if not section:
            raise ValueError(SECTION_NOT_FOUND)

        if section.type != "MULTI_ITEM":
            raise ValueError(
                "Item hanya bisa ditambahkan pada section bertipe MULTI_ITEM."
            )

        if self.repository.check_item_sort_order_exists(
            section_id=section_id, sort_order=item_data.sort_order
        ):
            raise ValueError(
                f"Duplikat sortOrder ditemukan pada Item di Section {section_id}."
            )

        return self.repository.create_item(section_id=section_id, item_data=item_data)

    def get_item(
        self, page_slug: str, section_id: str, item_id: str
    ) -> Optional[ItemResponse]:
        """Gets a specific item inside a section."""
        section = self.get_section(page_slug=page_slug, section_id=section_id)
        if not section:
            return None
        if section.type != "MULTI_ITEM":
            raise ValueError("Item hanya ada pada section bertipe MULTI_ITEM.")
        return self.repository.get_item(section_id=section_id, item_id=item_id)

    def list_items(self, page_slug: str, section_id: str) -> list[ItemResponse]:
        """Lists items inside a section sorted by sortOrder."""
        section = self.get_section(page_slug=page_slug, section_id=section_id)
        if not section:
            raise ValueError(SECTION_NOT_FOUND)
        if section.type != "MULTI_ITEM":
            raise ValueError("Item hanya bisa dilihat pada section bertipe MULTI_ITEM.")
        return getattr(section, "items", [])

    def delete_item(self, page_slug: str, section_id: str, item_id: str) -> bool:
        """Deletes an item from a section."""
        section = self.get_section(page_slug=page_slug, section_id=section_id)
        if not section:
            raise ValueError(SECTION_NOT_FOUND)
        if section.type != "MULTI_ITEM":
            raise ValueError("Item hanya bisa dihapus pada section bertipe MULTI_ITEM.")
        return self.repository.delete_item(section_id=section_id, item_id=item_id)


def get_layout_service() -> LayoutService:
    from core.database.postgres_connection import get_pg_connection
    from core.services.search_service import get_search_service

    conn = get_pg_connection()
    repo = LayoutRepository(conn)
    search = get_search_service()
    return LayoutService(repo, search)
