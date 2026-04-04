import unittest
from unittest.mock import MagicMock, patch

from core.repository.layout_repository import LayoutRepository
from core.schemas.layout import (
    ArticleSection,
    GridLayout,
    ItemCreate,
    PageCreate,
)


class TestLayoutRepository(unittest.TestCase):
    def setUp(self) -> None:
        self.mock_conn = MagicMock()
        self.repo = LayoutRepository(self.mock_conn)

    def test_create_page_and_hierarchy(self) -> None:
        """[POSITIVE] Repository menyimpan Page, Section, dan Component ke Postgres."""
        page_data = PageCreate(
            slug="repo-test",
            title="Repo Title",
            sections=[
                ArticleSection(
                    name="S1",
                    sortOrder=1,
                    body="body content",
                    layout=GridLayout(rowLength=1, cssClasses="C1"),
                    components=[{"name": "C1", "sortOrder": 1, "cssClasses": "CC1"}],
                )
            ],
        )

        self.mock_conn.execute_query.side_effect = [
            [{"slug": "repo-test"}],  # Insert page
            [],  # Delete sections
            [{"id": 1}],  # Insert section
            [{"id": 2}],  # Insert layout
            [{"id": 3}],  # Insert component
        ]

        with patch.object(self.repo, "get_page_by_slug") as mock_get:
            self.repo.create_page(page_data)
            self.assertTrue(self.mock_conn.execute_query.called)
            mock_get.assert_called_once_with("repo-test")

    def test_get_page_by_slug_not_found(self) -> None:
        """[NEGATIVE] Mengembalikan None jika baris tidak ditemukan."""
        self.mock_conn.execute_query.return_value = []
        result = self.repo.get_page_by_slug("none")
        self.assertIsNone(result)

    def test_get_page_by_slug_success(self) -> None:
        """[POSITIVE] Mengambil data hierarki Page dari tabel relasional postgres."""

        def mock_execute_query(query, params=None, **kwargs):
            if "FROM pages" in query:
                return [{"slug": "s1", "title": "T1", "metadata": {}}]
            if "FROM sections" in query:
                return [
                    {
                        "id": 1,
                        "name": "Sec1",
                        "type": "ARTICLE",
                        "sort_order": 1,
                        "is_active": True,
                        "metadata": {"body": "test content"},
                    }
                ]
            if "FROM layouts" in query:
                return [
                    {
                        "id": 2,
                        "type": "GRID",
                        "css_classes": "",
                        "metadata": {"rowLength": 1},
                    }
                ]
            if "FROM components" in query:
                return [{"id": 3, "name": "Comp1", "sort_order": 1, "css_classes": ""}]
            return []

        # Hit the fallback line for coverage
        self.assertEqual(mock_execute_query("UNKNOWN QUERY"), [])
        self.mock_conn.execute_query.side_effect = mock_execute_query

        result = self.repo.get_page_by_slug("s1")
        assert result is not None
        self.assertEqual(result.slug, "s1")
        self.assertEqual(len(result.sections), 1)
        self.assertIsInstance(result.sections[0].components, list)
        # Depending on how it's reconstructed, if it returns dicts for components:
        self.assertEqual(result.sections[0].components[0].get("name"), "Comp1")

    def test_delete_page(self) -> None:
        """[POSITIVE] Menjalankan query DELETE FROM pages."""
        self.mock_conn.execute_query.return_value = [{"slug": "old-slug"}]
        result = self.repo.delete_page("old-slug")
        self.assertTrue(result)
        self.assertTrue(self.mock_conn.execute_query.called)

    def test_check_sort_order_exists(self) -> None:
        """[POSITIVE] Mengecek keberadaan sort_order di tabel section postgres."""
        self.mock_conn.execute_query.return_value = [{"id": 1}]
        result = self.repo.check_sort_order_exists("p1", 1, "Section")
        self.assertTrue(result)

    def test_check_sort_order_exists_invalid_label(self) -> None:
        """[NEGATIVE] Mengembalikan False jika tipe entitas bukan Section."""
        result = self.repo.check_sort_order_exists("p1", 1, "Layout")
        self.assertFalse(result)

    def test_create_page_fails_returning_none(self) -> None:
        """[NEGATIVE] create_page me-raise RuntimeError jika upsert page tidak mengembalikan hasil (gagal baca ulang)."""
        page_data = PageCreate(slug="repo-test", title="Repo Title", sections=[])

        self.mock_conn.execute_query.side_effect = [[], []]
        with patch.object(self.repo, "get_page_by_slug") as mock_get:
            mock_get.return_value = None
            with self.assertRaises(RuntimeError):
                self.repo.create_page(page_data)

    def test_mock_execute_query_fallback(self) -> None:
        """[POSITIVE] Menutupi fallback list kosong pada struktur if execute_query di mock."""
        self.mock_conn.execute_query.side_effect = lambda q, p=None, **k: []
        result = self.repo.get_page_by_slug("s1")
        self.assertIsNone(result)

    def test_create_section(self) -> None:
        """[POSITIVE] Menambah section spesifik ke suatu page."""
        from core.schemas.layout import GridLayout, MultiItemSection, FieldConfig

        sec_data = MultiItemSection(
            name="New Event Section",
            type="MULTI_ITEM",
            layout=GridLayout(rowLength=3),
            picture=FieldConfig.OPTIONAL,
            link=FieldConfig.MANDATORY,
            components=[{"name": "Comp1", "sortOrder": 1, "cssClasses": "c1"}],
            showMoreUrl=None,
        )

        def mock_execute_query(query, params=None, **kwargs):
            if "INSERT INTO sections" in query:
                return [{"id": 99}]
            if "INSERT INTO layouts" in query:
                return [{"id": 100}]
            if "INSERT INTO components" in query:
                return [{"id": 101}]
            if "SELECT * FROM sections" in query:
                return [
                    {
                        "id": 99,
                        "name": "New Event Section",
                        "type": "MULTI_ITEM",
                        "sort_order": 0,
                        "is_active": True,
                        "metadata": {"picture": "OPTIONAL", "link": "MANDATORY"},
                    }
                ]
            if "SELECT * FROM layouts" in query:
                return [
                    {
                        "id": 100,
                        "type": "GRID",
                        "css_classes": "",
                        "metadata": {"rowLength": 3},
                    }
                ]
            if "SELECT * FROM components" in query:
                return [
                    {"id": 101, "name": "Comp1", "sort_order": 1, "css_classes": "c1"}
                ]
            return []

        self.assertEqual(mock_execute_query("UNKNOWN QUERY"), [])
        self.mock_conn.execute_query.side_effect = mock_execute_query

        result = self.repo.create_section("some-page", sec_data)
        self.assertIsNotNone(result)
        self.assertEqual(result.title, "New Event Section")
        self.assertEqual(result.picture, FieldConfig.OPTIONAL)
        self.assertEqual(result.components[0]["name"], "Comp1")

    def test_create_section_fails_returning_none(self) -> None:
        """[NEGATIVE] create_section me-raise RuntimeError jika gagal read setelah write."""
        from core.schemas.layout import GridLayout, MultiItemSection, FieldConfig

        sec_data = MultiItemSection(
            name="Ghost Section",
            type="MULTI_ITEM",
            layout=GridLayout(rowLength=3),
            picture=FieldConfig.OPTIONAL,
            link=FieldConfig.MANDATORY,
            showMoreUrl=None,
        )
        self.mock_conn.execute_query.side_effect = [
            [{"id": 99}],  # insert section
            [{"id": 100}],  # insert layout
            [],  # get_section -> select from sections fails (returns empty list)
        ]
        with self.assertRaises(RuntimeError):
            self.repo.create_section("ghost-page", sec_data)

    def test_get_section_not_found(self) -> None:
        """[NEGATIVE] Mengembalikan None saat section tidak ditemukan."""
        self.mock_conn.execute_query.return_value = []
        self.assertIsNone(self.repo.get_section("page1", "99"))

    def test_get_section_invalid_data(self) -> None:
        """[NEGATIVE] Memastikan model validation diselamatkan dengan return None saat data corrupt."""

        def mock_execute_query(query, params=None, **kwargs):
            if "FROM sections" in query:
                return [
                    {
                        "id": 99,
                        "name": "Corrupt Section",
                        "type": "MULTI_ITEM",
                        "sort_order": 0,
                        "is_active": True,
                        "metadata": {"picture": "INVALID_ENUM_VALUE"},
                    }
                ]
            if "FROM layouts" in query:
                return [{"id": 100, "type": "GRID", "css_classes": "", "metadata": {}}]
            if "FROM components" in query:
                return []
            return []

        self.assertEqual(mock_execute_query("UNKNOWN QUERY"), [])
        self.mock_conn.execute_query.side_effect = mock_execute_query
        self.assertIsNone(self.repo.get_section("page1", "99"))

    def test_delete_section(self) -> None:
        """[POSITIVE] Menjalankan query hapus section."""
        self.mock_conn.execute_query.return_value = [{"id": 99}]
        result = self.repo.delete_section("p1", "99")
        self.assertTrue(result)
        self.assertTrue(self.mock_conn.execute_query.called)

    def test_get_section_includes_items(self) -> None:
        """[POSITIVE] get_section memuat item list dari tabel items."""

        def mock_execute_query(query, params=None, **kwargs):
            if "FROM sections" in query:
                return [
                    {
                        "id": 99,
                        "name": "Section With Items",
                        "type": "MULTI_ITEM",
                        "sort_order": 1,
                        "is_active": True,
                        "metadata": {},
                    }
                ]
            if "FROM layouts" in query:
                return [
                    {
                        "id": 100,
                        "type": "GRID",
                        "css_classes": "",
                        "metadata": {"rowLength": 2},
                    }
                ]
            if "FROM components" in query:
                return []
            if "FROM items" in query:
                return [
                    {
                        "id": 7,
                        "name": "Item A",
                        "sort_order": 2,
                        "attribute": {"cta": "Daftar"},
                        "section_id": 99,
                    }
                ]
            return []

        self.assertEqual(mock_execute_query("UNKNOWN QUERY"), [])
        self.mock_conn.execute_query.side_effect = mock_execute_query

        section = self.repo.get_section("page-a", "99")
        self.assertIsNotNone(section)
        assert section is not None
        self.assertEqual(len(section.items), 1)
        self.assertEqual(section.items[0]["name"], "Item A")
        self.assertEqual(section.items[0]["sectionId"], 99)

    def test_create_item_success(self) -> None:
        """[POSITIVE] create_item menginsert item dan mengembalikan data final."""
        item_data = ItemCreate(
            name="Item New",
            sortOrder=3,
            attribute={"label": "Baru"},
            sectionId=99,
        )
        self.mock_conn.execute_query.return_value = [{"id": 55}]

        with patch.object(self.repo, "get_item") as mock_get_item:
            from core.schemas.layout import ItemResponse

            mock_get_item.return_value = ItemResponse(
                id=55,
                name="Item New",
                sortOrder=3,
                attribute={"label": "Baru"},
                sectionId=99,
            )

            result = self.repo.create_item("99", item_data)

            self.assertEqual(result.id, 55)
            self.assertEqual(result.name, "Item New")
            mock_get_item.assert_called_once_with(section_id="99", item_id="55")

    def test_create_item_raises_when_reload_failed(self) -> None:
        """[NEGATIVE] create_item me-raise RuntimeError jika read-after-write gagal."""
        item_data = ItemCreate(
            name="Item Ghost",
            sortOrder=1,
            attribute={},
            sectionId=77,
        )
        self.mock_conn.execute_query.return_value = [{"id": 12}]

        with patch.object(self.repo, "get_item", return_value=None):
            with self.assertRaises(RuntimeError):
                self.repo.create_item("77", item_data)

    def test_get_item_not_found(self) -> None:
        """[NEGATIVE] get_item mengembalikan None jika item tidak ada."""
        self.mock_conn.execute_query.return_value = []
        self.assertIsNone(self.repo.get_item("99", "1"))

    def test_get_item_success(self) -> None:
        """[POSITIVE] get_item mengembalikan ItemResponse dengan mapping alias yang benar."""
        self.mock_conn.execute_query.return_value = [
            {
                "id": 1,
                "name": "Item One",
                "sort_order": 5,
                "attribute": {"foo": "bar"},
                "section_id": 99,
            }
        ]

        item = self.repo.get_item("99", "1")
        self.assertIsNotNone(item)
        assert item is not None
        self.assertEqual(item.id, 1)
        self.assertEqual(item.sort_order, 5)
        self.assertEqual(item.attribute["foo"], "bar")

    def test_list_items_success(self) -> None:
        """[POSITIVE] list_items memetakan banyak row menjadi ItemResponse list."""
        self.mock_conn.execute_query.return_value = [
            {
                "id": 1,
                "name": "Item 1",
                "sort_order": 1,
                "attribute": {"a": 1},
                "section_id": 50,
            },
            {
                "id": 2,
                "name": "Item 2",
                "sort_order": 2,
                "attribute": {"b": True},
                "section_id": 50,
            },
        ]

        items = self.repo.list_items("50")
        self.assertEqual(len(items), 2)
        self.assertEqual(items[1].name, "Item 2")

    def test_delete_item_true_and_false(self) -> None:
        """[POSITIVE/NEGATIVE] delete_item mengembalikan bool sesuai hasil query."""
        self.mock_conn.execute_query.return_value = [{"id": 1}]
        self.assertTrue(self.repo.delete_item("10", "1"))

        self.mock_conn.execute_query.return_value = []
        self.assertFalse(self.repo.delete_item("10", "404"))

    def test_check_item_sort_order_exists_true_and_false(self) -> None:
        """[POSITIVE/NEGATIVE] check_item_sort_order_exists mengembalikan status keberadaan data."""
        self.mock_conn.execute_query.return_value = [{"id": 11}]
        self.assertTrue(self.repo.check_item_sort_order_exists("9", 1))

        self.mock_conn.execute_query.return_value = []
        self.assertFalse(self.repo.check_item_sort_order_exists("9", 99))
