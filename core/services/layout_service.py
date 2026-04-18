from typing import Optional

from core.repository.layout_repository import LayoutRepository
from core.schemas.layout import (
    ItemCreate,
    ItemResponse,
    PageCreate,
    PageResponse,
    SectionType,
)
from core.services.input_validator import InputValidator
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
        # Validate incoming page data to prevent injection via fields like slug/title
        InputValidator.sanitize_page_create(page_data)

        response = self.repository.create_page(page_data)
        return response

    def get_layout_page(self, slug: str) -> Optional[PageResponse]:
        """Fetches a page and filters for active sections only."""
        # Validate slug before passing to repository
        safe_slug = InputValidator.validate_slug(slug)
        page = self.repository.get_page_by_slug(safe_slug)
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
        safe_slug = InputValidator.validate_slug(page_slug)
        page = self.get_layout_page(safe_slug)
        if not page:
            raise ValueError(f"Page '{page_slug}' tidak ditemukan.")

        if section_data.type == "SNIPPET":
            InputValidator.sanitize_snippet_section(section_data)

        return self.repository.create_section(page_slug, section_data)

    def get_section(self, page_slug: str, section_id: str) -> Optional[SectionType]:
        """Gets a specific section inside a page."""
        safe_slug = InputValidator.validate_slug(page_slug)
        safe_section_id = InputValidator.validate_id(section_id)
        section = self.repository.get_section(safe_slug, safe_section_id)
        if not section:
            return None

        # Fetch items from repository
        if hasattr(section, "items"):
            items = self.repository.list_items(section_id=section_id)
            section.items = items
        return section

    def list_page_sections(self, page_slug: str) -> list[SectionType]:
        """Lists all active sections for a specific page."""
        safe_slug = InputValidator.validate_slug(page_slug)
        page = self.get_layout_page(safe_slug)
        if not page:
            raise ValueError(f"Page '{page_slug}' tidak ditemukan.")
        return page.sections

    def delete_section(self, page_slug: str, section_id: str) -> bool:
        """Deletes a section from a page."""
        safe_slug = InputValidator.validate_slug(page_slug)
        safe_section_id = InputValidator.validate_id(section_id)
        return self.repository.delete_section(safe_slug, safe_section_id)

    def create_item(
        self, page_slug: str, section_id: str, item_data: ItemCreate
    ) -> ItemResponse:
        """Adds a new item to a section with sortOrder validation."""
        safe_slug = InputValidator.validate_slug(page_slug)
        safe_section_id = InputValidator.validate_id(section_id)
        section = self.get_section(page_slug=safe_slug, section_id=safe_section_id)
        if not section:
            raise ValueError(SECTION_NOT_FOUND)

        if section.type != "MULTI_ITEM":
            raise ValueError(
                "Item hanya bisa ditambahkan pada section bertipe MULTI_ITEM."
            )

        # Validate sort order to ensure it's an integer and non-negative
        validated_sort = InputValidator.validate_sort_order(item_data.sort_order)
        if self.repository.check_item_sort_order_exists(
            section_id=safe_section_id, sort_order=validated_sort
        ):
            raise ValueError(
                f"Duplikat sortOrder ditemukan pada Item di Section {section_id}."
            )

        # sanitize any text fields in item_data if present
        if hasattr(item_data, "title"):
            item_data.title = InputValidator.validate_text_field(item_data.title)

        return self.repository.create_item(
            section_id=safe_section_id, item_data=item_data
        )

    def get_item(
        self, page_slug: str, section_id: str, item_id: str
    ) -> Optional[ItemResponse]:
        """Gets a specific item inside a section."""
        safe_slug = InputValidator.validate_slug(page_slug)
        safe_section_id = InputValidator.validate_id(section_id)
        safe_item_id = InputValidator.validate_id(item_id)
        section = self.get_section(page_slug=safe_slug, section_id=safe_section_id)
        if not section:
            return None
        if section.type != "MULTI_ITEM":
            raise ValueError("Item hanya ada pada section bertipe MULTI_ITEM.")
        return self.repository.get_item(
            section_id=safe_section_id, item_id=safe_item_id
        )

    def list_items(self, page_slug: str, section_id: str) -> list[ItemResponse]:
        """Lists items inside a section sorted by sortOrder."""
        safe_slug = InputValidator.validate_slug(page_slug)
        safe_section_id = InputValidator.validate_id(section_id)
        section = self.get_section(page_slug=safe_slug, section_id=safe_section_id)
        if not section:
            raise ValueError(SECTION_NOT_FOUND)
        if section.type != "MULTI_ITEM":
            raise ValueError("Item hanya bisa dilihat pada section bertipe MULTI_ITEM.")
        return getattr(section, "items", [])

    def delete_item(self, page_slug: str, section_id: str, item_id: str) -> bool:
        """Deletes an item from a section."""
        safe_slug = InputValidator.validate_slug(page_slug)
        safe_section_id = InputValidator.validate_id(section_id)
        safe_item_id = InputValidator.validate_id(item_id)
        section = self.get_section(page_slug=safe_slug, section_id=safe_section_id)
        if not section:
            raise ValueError(SECTION_NOT_FOUND)
        if section.type != "MULTI_ITEM":
            raise ValueError("Item hanya bisa dihapus pada section bertipe MULTI_ITEM.")
        return self.repository.delete_item(
            section_id=safe_section_id, item_id=safe_item_id
        )


def get_layout_service() -> LayoutService:
    from core.database.postgres_connection import get_pg_connection
    from core.services.search_service import get_search_service

    conn = get_pg_connection()
    repo = LayoutRepository(conn)
    search = get_search_service()
    return LayoutService(repo, search)
