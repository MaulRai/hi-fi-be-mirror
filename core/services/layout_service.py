from typing import Optional

from core.repository.layout_repository import LayoutRepository
from core.schemas.layout import MultiItemSection, PageCreate, PageResponse
from core.services.search_service import SearchService


class LayoutService:
    def __init__(
        self, repository: LayoutRepository, search_service: SearchService
    ) -> None:
        self.repository = repository
        self.search_service = search_service

    def create_layout_page(self, page_data: PageCreate) -> PageResponse:
        """Saves a page using repository with sortOrder validation and Search indexing."""
        # 1. Validate duplicated sort_order in request
        order_list = [s.sort_order for s in page_data.sections]
        if len(order_list) != len(set(order_list)):
            raise ValueError(
                "Duplikat sortOrder ditemukan pada Section dalam Page ini."
            )

        for sec in page_data.sections:
            c_orders = [
                c.get("sortOrder", 0) for c in sec.components
            ]  # Components is a list of dicts now
            if len(c_orders) != len(set(c_orders)):
                raise ValueError(
                    f"Duplikat sortOrder ditemukan pada Component dalam Section {sec.title}."
                )

        # 2. SearchService Integration: Generate embedding from page title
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

        # Filter active sections
        page.sections = [s for s in page.sections if s.is_active]
        return page

    def delete_layout_page(self, slug: str) -> bool:
        """Deletes a page using repository."""
        return self.repository.delete_page(slug)

    def create_section(
        self, page_slug: str, section_data: "MultiItemSection"
    ) -> "MultiItemSection":
        """Adds a section to an existing page."""
        page = self.get_layout_page(page_slug)
        if not page:
            raise ValueError(f"Page '{page_slug}' tidak ditemukan.")

        return self.repository.create_section(page_slug, section_data)

    def get_section(
        self, page_slug: str, section_id: str
    ) -> Optional["MultiItemSection"]:
        """Gets a specific section inside a page."""
        return self.repository.get_section(page_slug, section_id)

    def delete_section(self, page_slug: str, section_id: str) -> bool:
        """Deletes a section from a page."""
        return self.repository.delete_section(page_slug, section_id)


def get_layout_service() -> LayoutService:
    from core.database.postgres_connection import get_pg_connection
    from core.services.search_service import get_search_service

    conn = get_pg_connection()
    repo = LayoutRepository(conn)
    search = get_search_service()
    return LayoutService(repo, search)
