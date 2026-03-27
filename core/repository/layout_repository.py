from typing import Optional

from core.database.postgres_connection import PostgresConnection
from core.schemas.layout import PageCreate, PageResponse


class LayoutRepository:
    def __init__(self, connection: PostgresConnection) -> None:
        self.connection = connection

    def create_page(self, page_data: PageCreate) -> PageResponse:
        """Saves a page and its hierarchy in PostgreSQL."""
        raise NotImplementedError

    def get_page_by_slug(self, slug: str) -> Optional[PageResponse]:
        """Fetches a page and all its descendants using JOINS or multiple queries."""
        raise NotImplementedError

    def delete_page(self, slug: str) -> bool:
        """Deletes a page and all its descendants (cascade ON DELETE takes care of it)."""
        raise NotImplementedError

    def check_sort_order_exists(
        self, parent_slug: str, sort_order: int, label: str
    ) -> bool:
        """Check if sortOrder already exists in children of Page slug."""
        raise NotImplementedError
