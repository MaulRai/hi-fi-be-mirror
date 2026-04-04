import json
from typing import Optional

from core.database.postgres_connection import PostgresConnection
from core.schemas.layout import (
    ItemCreate,
    ItemResponse,
    MultiItemSection,
    PageCreate,
    PageResponse,
)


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
                INSERT INTO sections (page_slug, name, type, sort_order, is_active, metadata)
                VALUES (%s, %s, %s, %s, %s, %s) RETURNING id;
            """
            # Extract specific fields for MultiItem/Article/Banner as metadata
            sec_metadata = sec.model_dump(
                exclude={
                    "id",
                    "title",
                    "type",
                    "layout",
                    "sort_order",
                    "is_active",
                    "components",
                }
            )

            sec_res = self.connection.execute_query(
                sec_query,
                (
                    page_data.slug,
                    sec.title,
                    sec.type,
                    sec.sort_order,
                    sec.is_active,
                    json.dumps(sec_metadata),
                ),
            )
            section_id = sec_res[0]["id"]

            # Layout for section
            layout_query = """
                INSERT INTO layouts (section_id, type, css_classes, metadata)
                VALUES (%s, %s, %s, %s) RETURNING id;
            """
            layout_metadata = sec.layout.model_dump(exclude={"type", "css_classes"})
            self.connection.execute_query(
                layout_query,
                (
                    section_id,
                    sec.layout.type,
                    sec.layout.css_classes,
                    json.dumps(layout_metadata),
                ),
            )

            # Components
            for comp in sec.components:
                # Assuming comp is dict or can access name/sort_order
                comp_query = """
                    INSERT INTO components (section_id, name, sort_order, css_classes)
                    VALUES (%s, %s, %s, %s) RETURNING id;
                """
                self.connection.execute_query(
                    comp_query,
                    (
                        section_id,
                        comp.get("name"),
                        comp.get("sortOrder", 0),
                        comp.get("cssClasses"),
                    ),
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
                    **(layout_row.get("metadata") or {}),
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

            sec_payload = {
                "id": str(sec_id),
                "name": sec["name"],
                "type": sec.get("type", "MULTI_ITEM"),  # Fallback for old data
                "sortOrder": sec["sort_order"],
                "isActive": sec["is_active"],
                "layout": layout_dict,
                "components": components_data,
                **(sec.get("metadata") or {}),
            }
            sections_data.append(sec_payload)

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

    def create_section(
        self, page_slug: str, section_data: MultiItemSection
    ) -> MultiItemSection:
        sec_query = """
            INSERT INTO sections (page_slug, name, type, sort_order, is_active, metadata)
            VALUES (%s, %s, %s, %s, %s, %s) RETURNING id;
        """
        sec_metadata = section_data.model_dump(
            exclude={
                "id",
                "title",
                "type",
                "layout",
                "sort_order",
                "is_active",
                "components",
            }
        )

        sec_res = self.connection.execute_query(
            sec_query,
            (
                page_slug,
                section_data.title,
                section_data.type,
                section_data.sort_order,
                section_data.is_active,
                json.dumps(sec_metadata),
            ),
        )
        section_id = sec_res[0]["id"]

        layout_query = """
            INSERT INTO layouts (section_id, type, css_classes, metadata)
            VALUES (%s, %s, %s, %s) RETURNING id;
        """
        layout_metadata = section_data.layout.model_dump(
            exclude={"type", "css_classes"}
        )
        self.connection.execute_query(
            layout_query,
            (
                section_id,
                section_data.layout.type,
                section_data.layout.css_classes,
                json.dumps(layout_metadata),
            ),
        )

        for comp in section_data.components:
            comp_query = """
                INSERT INTO components (section_id, name, sort_order, css_classes)
                VALUES (%s, %s, %s, %s) RETURNING id;
            """
            self.connection.execute_query(
                comp_query,
                (
                    section_id,
                    comp.get("name"),
                    comp.get("sortOrder", 0),
                    comp.get("cssClasses"),
                ),
            )

        created_section = self.get_section(page_slug, str(section_id))
        if not created_section:
            raise RuntimeError("Gagal memuat ulang Section yang baru dibuat.")
        return created_section

    def get_section(
        self, page_slug: str, section_id: str
    ) -> Optional[MultiItemSection]:
        sec_res = self.connection.execute_query(
            "SELECT * FROM sections WHERE page_slug = %s AND id = %s",
            (page_slug, section_id),
        )
        if not sec_res:
            return None
        sec = sec_res[0]

        layout_res = self.connection.execute_query(
            "SELECT * FROM layouts WHERE section_id = %s", (section_id,)
        )
        layout_dict = {}
        if layout_res:
            layout_row = layout_res[0]
            layout_dict = {
                "id": str(layout_row["id"]),
                "type": layout_row["type"],
                "cssClasses": layout_row["css_classes"],
                **(layout_row.get("metadata") or {}),
            }

        comp_res = self.connection.execute_query(
            "SELECT * FROM components WHERE section_id = %s ORDER BY sort_order ASC",
            (section_id,),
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

        item_res = self.connection.execute_query(
            "SELECT * FROM items WHERE section_id = %s ORDER BY sort_order ASC",
            (section_id,),
        )
        items_data = []
        for item in item_res:
            items_data.append(
                {
                    "id": item["id"],
                    "name": item["name"],
                    "sortOrder": item["sort_order"],
                    "attribute": item.get("attribute") or {},
                    "sectionId": item["section_id"],
                }
            )

        sec_payload = {
            "id": str(sec["id"]),
            "name": sec["name"],
            "type": sec.get("type", "MULTI_ITEM"),
            "sortOrder": sec["sort_order"],
            "isActive": sec["is_active"],
            "layout": layout_dict,
            "components": components_data,
            **(sec.get("metadata") or {}),
            "items": items_data,
        }

        try:
            return MultiItemSection.model_validate(sec_payload)
        except Exception:
            return None

    def delete_section(self, page_slug: str, section_id: str) -> bool:
        res = self.connection.execute_query(
            "DELETE FROM sections WHERE page_slug = %s AND id = %s RETURNING id",
            (page_slug, section_id),
        )
        return len(res) > 0

    def create_item(self, section_id: str, item_data: ItemCreate) -> ItemResponse:
        query = """
            INSERT INTO items (section_id, name, sort_order, attribute)
            VALUES (%s, %s, %s, %s)
            RETURNING id;
        """
        result = self.connection.execute_query(
            query,
            (
                section_id,
                item_data.name,
                item_data.sort_order,
                json.dumps(item_data.attribute),
            ),
        )
        item_id = result[0]["id"]
        created_item = self.get_item(section_id=section_id, item_id=str(item_id))
        if not created_item:
            raise RuntimeError("Gagal memuat ulang Item yang baru dibuat.")
        return created_item

    def get_item(self, section_id: str, item_id: str) -> Optional[ItemResponse]:
        res = self.connection.execute_query(
            "SELECT * FROM items WHERE id = %s AND section_id = %s",
            (item_id, section_id),
        )
        if not res:
            return None

        item = res[0]
        return ItemResponse.model_validate(
            {
                "id": item["id"],
                "name": item["name"],
                "sortOrder": item["sort_order"],
                "attribute": item.get("attribute") or {},
                "sectionId": item["section_id"],
            }
        )

    def list_items(self, section_id: str) -> list[ItemResponse]:
        res = self.connection.execute_query(
            "SELECT * FROM items WHERE section_id = %s ORDER BY sort_order ASC",
            (section_id,),
        )
        items: list[ItemResponse] = []
        for item in res:
            items.append(
                ItemResponse.model_validate(
                    {
                        "id": item["id"],
                        "name": item["name"],
                        "sortOrder": item["sort_order"],
                        "attribute": item.get("attribute") or {},
                        "sectionId": item["section_id"],
                    }
                )
            )
        return items

    def delete_item(self, section_id: str, item_id: str) -> bool:
        res = self.connection.execute_query(
            "DELETE FROM items WHERE id = %s AND section_id = %s RETURNING id",
            (item_id, section_id),
        )
        return len(res) > 0

    def check_item_sort_order_exists(self, section_id: str, sort_order: int) -> bool:
        res = self.connection.execute_query(
            "SELECT id FROM items WHERE section_id = %s AND sort_order = %s LIMIT 1",
            (section_id, sort_order),
        )
        return len(res) > 0
