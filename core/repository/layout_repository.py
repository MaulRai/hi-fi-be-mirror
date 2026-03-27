import json
from typing import Optional

from core.database.postgres_connection import PostgresConnection
from core.schemas.layout import PageCreate, PageResponse


class LayoutRepository:
    def __init__(self, connection: PostgresConnection) -> None:
        self.connection = connection

    def create_page(self, page_data: PageCreate) -> PageResponse:
        """Saves a page and its hierarchy in PostgreSQL."""
        # 1. UPSERT Page
        page_query = """
            INSERT INTO pages (slug, title, metadata)
            VALUES (%s, %s, %s)
            ON CONFLICT (slug) DO UPDATE
            SET title = EXCLUDED.title, metadata = EXCLUDED.metadata
            RETURNING slug;
        """
        self.connection.execute_query(
            page_query,
            (page_data.slug, page_data.title, json.dumps(page_data.metadata)),
        )

        # Hapus sections lama jika ini proses update agar tidak duplikat (Idempotency)
        self.connection.execute_query(
            "DELETE FROM sections WHERE page_slug = %s", (page_data.slug,)
        )

        # 2. Iterate Sections and create them
        for sec in page_data.sections:
            sec_query = """
                INSERT INTO sections (page_slug, name, sort_order, is_active)
                VALUES (%s, %s, %s, %s) RETURNING id;
            """
            sec_res = self.connection.execute_query(
                sec_query, (page_data.slug, sec.name, sec.sortOrder, sec.isActive)
            )
            section_id = sec_res[0]["id"]

            # Layout for section
            layout_query = """
                INSERT INTO layouts (section_id, type, css_classes)
                VALUES (%s, %s, %s) RETURNING id;
            """
            self.connection.execute_query(
                layout_query, (section_id, sec.layout.type, sec.layout.cssClasses)
            )

            # Components
            for comp in sec.components:
                comp_query = """
                    INSERT INTO components (section_id, name, sort_order, css_classes)
                    VALUES (%s, %s, %s, %s) RETURNING id;
                """
                self.connection.execute_query(
                    comp_query, (section_id, comp.name, comp.sortOrder, comp.cssClasses)
                )

        # Re-fetch everything recursively to return the response
        page = self.get_page_by_slug(page_data.slug)
        if not page:
            raise RuntimeError("Gagal membuat Page.")
        return page

    def get_page_by_slug(self, slug: str) -> Optional[PageResponse]:
        """Fetches a page and all its descendants using JOINS or multiple queries."""
        page_res = self.connection.execute_query(
            "SELECT * FROM pages WHERE slug = %s", (slug,)
        )
        if not page_res:
            return None

        p_node = page_res[0]

        # Fetch sections
        sec_res = self.connection.execute_query(
            "SELECT * FROM sections WHERE page_slug = %s ORDER BY sort_order ASC",
            (slug,),
        )

        sections_data = []
        for sec in sec_res:
            sec_id = sec["id"]

            # Layout
            layout_res = self.connection.execute_query(
                "SELECT * FROM layouts WHERE section_id = %s", (sec_id,)
            )
            layout_dict = {}
            if layout_res:
                layout_row = layout_res[0]
                layout_dict = {
                    "id": str(layout_row["id"]),
                    "type": layout_row["type"],
                    "cssClasses": layout_row["css_classes"],
                }

            # Components
            comp_res = self.connection.execute_query(
                "SELECT * FROM components WHERE section_id = %s ORDER BY sort_order ASC",
                (sec_id,),
            )
            components_data = []
            for c in comp_res:
                components_data.append(
                    {
                        "id": str(c["id"]),
                        "name": c["name"],
                        "sortOrder": c["sort_order"],
                        "cssClasses": c["css_classes"],
                        "items": [],
                    }
                )

            sections_data.append(
                {
                    "id": str(sec_id),
                    "name": sec["name"],
                    "sortOrder": sec["sort_order"],
                    "isActive": sec["is_active"],
                    "layout": layout_dict,
                    "components": components_data,
                }
            )

        return PageResponse.model_validate(
            {
                "id": p_node["slug"],
                "slug": p_node["slug"],
                "title": p_node["title"],
                "metadata": p_node["metadata"],
                "sections": sections_data,
            }
        )

    def delete_page(self, slug: str) -> bool:
        """Deletes a page and all its descendants (cascade ON DELETE takes care of it)."""
        res = self.connection.execute_query(
            "DELETE FROM pages WHERE slug = %s RETURNING slug", (slug,)
        )
        return len(res) > 0

    def check_sort_order_exists(
        self, parent_slug: str, sort_order: int, label: str
    ) -> bool:
        """Check if sortOrder already exists in children of Page slug."""
        if label.lower() == "section":
            res = self.connection.execute_query(
                "SELECT id FROM sections WHERE page_slug = %s AND sort_order = %s LIMIT 1",
                (parent_slug, sort_order),
            )
            return len(res) > 0
        return False
