from typing import Optional

from core.database.neo4j_connection import Neo4jConnection
from core.schemas.layout import PageCreate, PageResponse


class LayoutRepository:
    def __init__(self, connection: Neo4jConnection) -> None:
        self.connection = connection

    def create_page(self, page_data: PageCreate) -> PageResponse:
        """Saves a page and its hierarchy in Neo4j."""
        raise NotImplementedError

    def get_page_by_slug(self, slug: str) -> Optional[PageResponse]:
        """Fetches a page and all its descendants."""
        raise NotImplementedError

    def delete_page(self, slug: str) -> bool:
        """Deletes a page and all its descendants (cascade)."""
        raise NotImplementedError

    def check_sort_order_exists(
        self, parent_slug: str, sort_order: int, label: str
    ) -> bool:
        """Check if sortOrder already exists in children of Page slug."""
        raise NotImplementedError
