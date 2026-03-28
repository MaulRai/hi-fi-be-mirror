import unittest
from unittest.mock import MagicMock

from core.repository.layout_repository import LayoutRepository
from core.schemas.layout import (
    ComponentCreate,
    LayoutCreate,
    LayoutResponse,
    PageCreate,
    PageResponse,
    SectionCreate,
    SectionResponse,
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
            sections=[
                SectionCreate(
                    name="Hero",
                    sortOrder=1,
                    layout=LayoutCreate(type="hero", cssClasses="bg-blue"),
                    components=[
                        ComponentCreate(
                            name="Welcome Text",
                            sortOrder=1,
                            cssClasses="text-bold",
                            items=[],
                        )
                    ],
                )
            ],
        )

        # Mocking return value
        expected_response = PageResponse(
            id="node-123",
            slug="home-page",
            title="Home",
            sections=[],  # abbreviated for test
        )
        self.mock_repo.create_page.return_value = expected_response

        # Execute
        result = self.service.create_layout_page(page_data)

        # Assert
        self.assertEqual(result.slug, "home-page")
        self.assertEqual(result.title, "Home")
        self.mock_repo.create_page.assert_called_once_with(page_data)

    def test_duplicate_sort_order_page_level(self) -> None:
        """[NEGATIVE] Gagal simpan jika sortOrder pada Section duplikat di Page yang sama."""
        page_data = PageCreate(
            slug="test-page",
            title="Test",
            sections=[
                SectionCreate(name="S1", sortOrder=1, layout=LayoutCreate(type="one")),
                SectionCreate(name="S2", sortOrder=1, layout=LayoutCreate(type="two")),
            ],
        )

        with self.assertRaises(ValueError) as context:
            self.service.create_layout_page(page_data)

        self.assertIn("Duplikat sortOrder", str(context.exception))

    def test_fetch_active_only_sections(self) -> None:
        """[POSITIVE] Fetching page hanya mengembalikan Section yang isActive=True."""
        slug = "my-page"
        mock_response = PageResponse(
            id="page-1",
            slug=slug,
            title="My Page",
            sections=[
                SectionResponse(
                    id="sec-1",
                    name="Active Sec",
                    sortOrder=1,
                    isActive=True,
                    layout=LayoutResponse(id="l1", type="t1", cssClasses=""),
                    components=[],
                ),
                SectionResponse(
                    id="sec-2",
                    name="Inactive Sec",
                    sortOrder=2,
                    isActive=False,
                    layout=LayoutResponse(id="l2", type="t2", cssClasses=""),
                    components=[],
                ),
            ],
        )
        # Convert MagicMock list back to proper responses for comparison if needed
        # but for simplicity, the service logic should filter it
        self.mock_repo.get_page_by_slug.return_value = mock_response

        # Execute
        result = self.service.get_layout_page(slug)

        # Assert: Service should have filtered the inactive section
        assert result is not None
        self.assertEqual(len(result.sections), 1)
        self.assertTrue(result.sections[0].isActive)

    def test_cascade_delete_page(self) -> None:
        """[POSITIVE] Menghapus Page memicu cascading delete."""
        slug = "deleted-page"
        self.mock_repo.delete_page.return_value = True

        # Execute
        result = self.service.delete_layout_page(slug)

        # Assert
        self.assertTrue(result)
        self.mock_repo.delete_page.assert_called_once_with(slug)

    def test_css_classes_metadata_storage(self) -> None:
        """[POSITIVE] Metadata cssClasses tersimpan dan terpanggil dengan benar."""
        # Verification that it exists is already part of schema,
        # but service logic must ensure it's not lost.
        page_response = PageResponse(
            id="p1",
            slug="css-test",
            title="CSS",
            sections=[
                SectionResponse(
                    id="s1",
                    name="S1",
                    sortOrder=1,
                    isActive=True,
                    layout=LayoutResponse(
                        id="l1", type="l1", cssClasses="custom-class"
                    ),
                    components=[],
                )
            ],
        )
        self.mock_repo.get_page_by_slug.return_value = page_response

        result = self.service.get_layout_page("css-test")

        assert result is not None
        self.assertEqual(result.sections[0].layout.cssClasses, "custom-class")

    def test_duplicate_sort_order_component_level(self) -> None:
        """[NEGATIVE] Gagal simpan jika sortOrder pada Component duplikat dalam Section."""
        page_data = PageCreate(
            slug="test-comp-duplicate",
            title="Test",
            sections=[
                SectionCreate(
                    name="S1",
                    sortOrder=1,
                    layout=LayoutCreate(type="one"),
                    components=[
                        ComponentCreate(name="C1", sortOrder=1),
                        ComponentCreate(name="C2", sortOrder=1),
                    ],
                ),
            ],
        )

        with self.assertRaises(ValueError) as context:
            self.service.create_layout_page(page_data)

        self.assertIn(
            "Duplikat sortOrder ditemukan pada Component", str(context.exception)
        )

    def test_get_layout_page_not_found(self) -> None:
        """[NEGATIVE] Mengembalikan None jika Page tidak ditemukan."""
        self.mock_repo.get_page_by_slug.return_value = None
        result = self.service.get_layout_page("non-existent")
        self.assertIsNone(result)

    def test_create_page_search_exception(self) -> None:
        """[EDGE] Tetap menyimpan Page meskipun SearchService (embedding) error."""
        page_data = PageCreate(slug="p1", title="T1", sections=[])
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

        page_data = PageCreate(slug="sync-page", title="Sync Title", sections=[])

        # Execute
        self.service.create_layout_page(page_data)

        # Assert: Verifikasi SearchService.sync_layout_page dipanggil
        # Ini akan FAILED (RED) karena logic pemanggilannya belum ada
        self.mock_search.sync_layout_page.assert_called_once_with(
            slug="sync-page", title="Sync Title"
        )
