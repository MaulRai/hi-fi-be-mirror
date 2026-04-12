import unittest
from unittest.mock import MagicMock

from core.repository.layout_repository import LayoutRepository
from core.schemas.layout import (
    ArticleSection,
    GridLayout,
    ItemCreate,
    ItemResponse,
    PageCreate,
    PageResponse,
)
from core.services.layout_service import LayoutService
from core.services.search_service import SearchService


class TestLayoutService(unittest.TestCase):
    def setUp(self) -> None:
        self.mock_repo = MagicMock(spec=LayoutRepository)
        self.mock_search = MagicMock(spec=SearchService)
        self.service = LayoutService(self.mock_repo, self.mock_search)

    def test_create_page_success(self) -> None:
        """[POSITIVE] Berhasil membuat Page baru dengan struktur lengkap."""
        page_data = PageCreate(
            slug="home-page",
            title="Home",
        )

        expected_response = PageResponse(
            id="123",
            slug="home-page",
            title="Home",
            sections=[],  # abbreviated for test
            metadata={},
        )
        self.mock_repo.create_page.return_value = expected_response

        # Execute
        result = self.service.create_layout_page(page_data)

        # Assert
        self.assertEqual(result.slug, "home-page")
        self.assertEqual(result.title, "Home")
        self.mock_repo.create_page.assert_called_once_with(page_data)

    def test_fetch_active_only_sections(self) -> None:
        """[POSITIVE] Fetching page hanya mengembalikan Section yang is_active=True."""
        slug = "my-page"
        mock_response = PageResponse(
            id="page-1",
            slug=slug,
            title="My Page",
            sections=[],  # Service will now populate this via list_sections
        )

        from core.schemas.layout import FieldConfig, MultiItemSection

        # Sections to be returned by list_sections
        sections = [
            MultiItemSection(
                name="Active Sec",
                sortOrder=1,
                isActive=True,
                type="MULTI_ITEM",
                picture=FieldConfig.NONE,
                link=FieldConfig.NONE,
                layout=GridLayout(rowLength=1),
                showMoreUrl=None,
            ),
            ArticleSection(
                name="Inactive Sec",
                sortOrder=2,
                isActive=False,
                body="Test inactive",
                layout=GridLayout(rowLength=2),
            ),
        ]

        self.mock_repo.get_page_by_slug.return_value = mock_response
        self.mock_repo.list_sections.return_value = sections

        # Execute
        result = self.service.get_layout_page(slug)

        # Assert: Service should have filtered the inactive section
        assert result is not None
        self.assertEqual(len(result.sections), 1)
        self.assertTrue(result.sections[0].is_active)

    def test_cascade_delete_page(self) -> None:
        """[POSITIVE] Menghapus Page memicu cascading delete."""
        slug = "deleted-page"
        self.mock_repo.delete_page.return_value = True

        # Execute
        result = self.service.delete_layout_page(slug)

        # Assert
        self.assertTrue(result)
        self.mock_repo.delete_page.assert_called_once_with(slug)

    def test_create_section_success(self) -> None:
        """[POSITIVE] Berhasil memanggil metode repo untuk membuat Section dalam Page."""
        from core.schemas.layout import FieldConfig, GridLayout, MultiItemSection

        sec_data = MultiItemSection(
            name="Upcoming Event",
            type="MULTI_ITEM",
            layout=GridLayout(rowLength=3),
            picture=FieldConfig.OPTIONAL,
            link=FieldConfig.MANDATORY,
            showMoreUrl=None,
        )

        mock_page = PageResponse(
            id="page-123",
            slug="schedule-page",
            title="Schedule",
            metadata={},
            sections=[],
        )
        self.mock_repo.get_page_by_slug.return_value = mock_page
        self.mock_repo.create_section.return_value = sec_data

        result = self.service.create_section("schedule-page", sec_data)

        self.assertEqual(result.title, "Upcoming Event")
        self.mock_repo.create_section.assert_called_once_with("schedule-page", sec_data)

    def test_create_section_page_not_found(self) -> None:
        """[NEGATIVE] Gagal menambah section jika parent page tidak eksis."""
        from core.schemas.layout import GridLayout, MultiItemSection

        sec_data = MultiItemSection(
            name="Ghost Section",
            type="MULTI_ITEM",
            layout=GridLayout(rowLength=1),
            showMoreUrl=None,
        )
        self.mock_repo.get_page_by_slug.return_value = None

        with self.assertRaises(ValueError):
            self.service.create_section("ghost-page", sec_data)

        self.mock_repo.create_section.assert_not_called()

    def test_get_section(self) -> None:
        """[POSITIVE] Mengambil detail MultiItemSection."""
        from core.schemas.layout import GridLayout, MultiItemSection

        sec_data = MultiItemSection(
            name="Found Section",
            type="MULTI_ITEM",
            layout=GridLayout(rowLength=1),
            showMoreUrl=None,
        )
        self.mock_repo.get_section.return_value = sec_data
        self.mock_repo.list_items.return_value = []

        result = self.service.get_section("schedule-page", "sec-1")
        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(result.title, "Found Section")
        self.mock_repo.get_section.assert_called_once_with("schedule-page", "sec-1")
        self.mock_repo.list_items.assert_called_once_with(section_id="sec-1")

    def test_list_page_sections_success(self) -> None:
        """[POSITIVE] Mengembalikan list aktif section."""
        from core.schemas.layout import GridLayout, MultiItemSection

        sec = MultiItemSection(
            name="Sec",
            type="MULTI_ITEM",
            layout=GridLayout(rowLength=1),
            showMoreUrl=None,
        )
        mock_page = PageResponse(id="p1", slug="page-1", title="Title", sections=[sec])
        self.mock_repo.get_page_by_slug.return_value = mock_page
        self.mock_repo.list_sections.return_value = [sec]
        result = self.service.list_page_sections("page-1")
        self.assertEqual(len(result), 1)

    def test_list_page_sections_not_found(self) -> None:
        """[NEGATIVE] Error jika page tidak ditemukan."""
        self.mock_repo.get_page_by_slug.return_value = None
        with self.assertRaises(ValueError):
            self.service.list_page_sections("none")

    def test_delete_section(self) -> None:
        """[POSITIVE] Memastikan service memanggil repo delete_section."""
        self.mock_repo.delete_section.return_value = True

        result = self.service.delete_section("schedule-page", "sec-123")
        self.assertTrue(result)
        self.mock_repo.delete_section.assert_called_once_with(
            "schedule-page", "sec-123"
        )

    def test_get_layout_page_not_found(self) -> None:
        """[NEGATIVE] Mengembalikan None jika Page tidak ditemukan."""
        self.mock_repo.get_page_by_slug.return_value = None
        result = self.service.get_layout_page("non-existent")
        self.assertIsNone(result)

    def test_create_page_search_exception(self) -> None:
        """[EDGE] Tetap menyimpan Page meskipun SearchService (embedding) error."""
        page_data = PageCreate(slug="p1", title="T1")
        self.mock_search._get_embeddings.side_effect = Exception("AI Down")

        expected_response = PageResponse(id="1", slug="p1", title="T1", sections=[])
        self.mock_repo.create_page.return_value = expected_response

        # Execute should not raise exception because of try-except block
        result = self.service.create_layout_page(page_data)

        self.assertEqual(result.slug, "p1")
        self.mock_repo.create_page.assert_called_once()

    def test_get_layout_service_provider(self) -> None:
        """[POSITIVE] Berhasil menginisialisasi LayoutService melalui provider."""
        from core.services.layout_service import get_layout_service

        # Patching to avoid actual DB connection during test if not needed
        # but just calling it should cover the lines.
        # We need to mock the dependencies to avoid real connections.
        with (
            unittest.mock.patch("core.database.postgres_connection.get_pg_connection"),
            unittest.mock.patch("core.services.search_service.get_search_service"),
        ):
            service = get_layout_service()
            self.assertIsInstance(service, LayoutService)

    def test_sync_layout_to_search_context(self) -> None:
        """[POSITIVE] Berhasil mengirimkan konteks layout ke Neo4j via SearchService."""
        # Setup mock agar create_page berjalan
        self.mock_repo.create_page.return_value = PageResponse(
            id="1", slug="sync-page", title="Sync Title", sections=[]
        )

        page_data = PageCreate(slug="sync-page", title="Sync Title")

        # Execute
        self.service.create_layout_page(page_data)

        # Assert: Verifikasi SearchService.sync_layout_page dipanggil
        # Ini akan FAILED (RED) karena logic pemanggilannya belum ada
        self.mock_search.sync_layout_page.assert_called_once_with(
            slug="sync-page", title="Sync Title"
        )

    def test_create_item_section_not_found(self) -> None:
        """[NEGATIVE] create_item me-raise ValueError jika section tidak ditemukan."""
        self.mock_repo.get_section.return_value = None
        payload = ItemCreate(
            name="Item 1",
            sortOrder=1,
            attribute={"k": "v"},
        )

        with self.assertRaises(ValueError):
            self.service.create_item("page-1", "99", payload)

        self.mock_repo.create_item.assert_not_called()

    def test_create_item_duplicate_sort_order(self) -> None:
        """[NEGATIVE] create_item menolak sortOrder duplikat pada section yang sama."""
        mock_section = MagicMock()
        mock_section.type = "MULTI_ITEM"
        self.mock_repo.get_section.return_value = mock_section
        self.mock_repo.check_item_sort_order_exists.return_value = True
        payload = ItemCreate(
            name="Item Duplicate",
            sortOrder=2,
            attribute={},
        )

        with self.assertRaisesRegex(
            ValueError, "Duplikat sortOrder ditemukan pada Item di Section"
        ):
            self.service.create_item("page-1", "99", payload)

        self.mock_repo.create_item.assert_not_called()

    def test_create_item_success(self) -> None:
        """[POSITIVE] create_item memanggil repo create_item jika validasi lolos."""
        mock_section = MagicMock()
        mock_section.type = "MULTI_ITEM"
        self.mock_repo.get_section.return_value = mock_section
        self.mock_repo.check_item_sort_order_exists.return_value = False
        expected = ItemResponse(
            id=1,
            name="Item Ok",
            sortOrder=3,
            attribute={"x": 1},
            sectionId=99,
        )
        self.mock_repo.create_item.return_value = expected
        payload = ItemCreate(
            name="Item Ok",
            sortOrder=3,
            attribute={"x": 1},
        )

        result = self.service.create_item("page-1", "99", payload)

        self.assertEqual(result.id, 1)
        self.mock_repo.create_item.assert_called_once_with(
            section_id="99", item_data=payload
        )

    def test_create_item_invalid_section_type(self) -> None:
        """[NEGATIVE] me-raise ValueError jika tipe section bukan MULTI_ITEM."""
        mock_section = MagicMock()
        mock_section.type = "BANNER"
        self.mock_repo.get_section.return_value = mock_section
        payload = ItemCreate(name="Item Invalid", sortOrder=1, attribute={})

        with self.assertRaisesRegex(
            ValueError, "Item hanya bisa ditambahkan pada section bertipe MULTI_ITEM"
        ):
            self.service.create_item("page-1", "99", payload)

    def test_get_item_invalid_section_type(self) -> None:
        """[NEGATIVE] me-raise ValueError jika tipe section bukan MULTI_ITEM."""
        mock_section = MagicMock()
        mock_section.type = "BANNER"
        self.mock_repo.get_section.return_value = mock_section

        with self.assertRaisesRegex(
            ValueError, "Item hanya ada pada section bertipe MULTI_ITEM"
        ):
            self.service.get_item("page-1", "99", "1")

    def test_list_items_invalid_section_type(self) -> None:
        """[NEGATIVE] me-raise ValueError jika tipe section bukan MULTI_ITEM."""
        mock_section = MagicMock()
        mock_section.type = "ARTICLE"
        self.mock_repo.get_section.return_value = mock_section

        with self.assertRaisesRegex(
            ValueError, "Item hanya bisa dilihat pada section bertipe MULTI_ITEM"
        ):
            self.service.list_items("page-1", "99")

    def test_delete_item_invalid_section_type(self) -> None:
        """[NEGATIVE] me-raise ValueError jika tipe section bukan MULTI_ITEM."""
        mock_section = MagicMock()
        mock_section.type = "BANNER"
        self.mock_repo.get_section.return_value = mock_section

        with self.assertRaisesRegex(
            ValueError, "Item hanya bisa dihapus pada section bertipe MULTI_ITEM"
        ):
            self.service.delete_item("page-1", "99", "1")

    def test_get_item_section_not_found(self) -> None:
        """[NEGATIVE] get_item mengembalikan None jika section parent tidak ada."""
        self.mock_repo.get_section.return_value = None

        result = self.service.get_item("page-1", "99", "1")

        self.assertIsNone(result)
        self.mock_repo.get_item.assert_not_called()

    def test_get_item_success(self) -> None:
        """[POSITIVE] get_item meneruskan ke repository saat section ada."""
        mock_section = MagicMock()
        mock_section.type = "MULTI_ITEM"
        self.mock_repo.get_section.return_value = mock_section
        expected = ItemResponse(
            id=2,
            name="Item 2",
            sortOrder=4,
            attribute={},
            sectionId=99,
        )
        self.mock_repo.get_item.return_value = expected

        result = self.service.get_item("page-1", "99", "2")

        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(result.name, "Item 2")
        self.mock_repo.get_item.assert_called_once_with(section_id="99", item_id="2")

    def test_list_items_section_not_found(self) -> None:
        """[NEGATIVE] list_items me-raise ValueError jika section tidak ditemukan."""
        self.mock_repo.get_section.return_value = None

        with self.assertRaises(ValueError):
            self.service.list_items("page-1", "99")

        self.mock_repo.list_items.assert_not_called()

    def test_list_items_success(self) -> None:
        """[POSITIVE] list_items mengembalikan data dari repository saat section ada."""
        mock_section = MagicMock()
        mock_section.type = "MULTI_ITEM"
        mock_items = [
            ItemResponse(
                id=1,
                name="Item 1",
                sortOrder=1,
                attribute={"badge": "new"},
                sectionId=99,
            )
        ]
        self.mock_repo.get_section.return_value = mock_section
        self.mock_repo.list_items.return_value = mock_items

        result = self.service.list_items("page-1", "99")

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].name, "Item 1")

    def test_delete_item_section_not_found(self) -> None:
        """[NEGATIVE] delete_item me-raise ValueError jika section tidak ditemukan."""
        self.mock_repo.get_section.return_value = None

        with self.assertRaises(ValueError):
            self.service.delete_item("page-1", "99", "1")

        self.mock_repo.delete_item.assert_not_called()

    def test_delete_item_success(self) -> None:
        """[POSITIVE] delete_item meneruskan penghapusan item ke repository."""
        mock_section = MagicMock()
        mock_section.type = "MULTI_ITEM"
        self.mock_repo.get_section.return_value = mock_section
        self.mock_repo.delete_item.return_value = True

        result = self.service.delete_item("page-1", "99", "10")

        self.assertTrue(result)
        self.mock_repo.delete_item.assert_called_once_with(
            section_id="99", item_id="10"
        )

    def test_list_page_sections_success(self) -> None:
        """[POSITIVE] list_page_sections mengembalikan daftar seksi dari page."""
        from core.schemas.layout import ArticleSection, GridLayout

        real_section = ArticleSection(
            name="S1",
            sortOrder=1,
            isActive=True,
            body="B1",
            layout=GridLayout(rowLength=1),
            components=[],
        )
        mock_page = PageResponse(id="1", slug="p1", title="T1", sections=[real_section])
        self.mock_repo.get_page_by_slug.return_value = mock_page
        self.mock_repo.list_sections.return_value = mock_page.sections

        result = self.service.list_page_sections("p1")
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].title, "S1")

    def test_list_page_sections_not_found(self) -> None:
        """[NEGATIVE] list_page_sections me-raise ValueError jika page tidak ada."""
        self.mock_repo.get_page_by_slug.return_value = None

        with self.assertRaises(ValueError):
            self.service.list_page_sections("ghost")
