from typing import Optional

from core.repository.layout_repository import LayoutRepository
from core.schemas.layout import PageCreate, PageResponse
from core.services.search_service import SearchService


class LayoutService:
    def __init__(
        self, repository: LayoutRepository, search_service: SearchService
    ) -> None:
        self.repository = repository
        self.search_service = search_service

    def create_layout_page(self, page_data: PageCreate) -> PageResponse:
        """Saves a page using repository with sortOrder validation and Search indexing."""
        raise NotImplementedError

    def get_layout_page(self, slug: str) -> Optional[PageResponse]:
        """Fetches a page and filters for active sections only."""
        raise NotImplementedError

    def delete_layout_page(self, slug: str) -> bool:
        """Deletes a page using repository."""
        raise NotImplementedError
