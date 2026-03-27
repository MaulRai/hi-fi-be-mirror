import unittest
from unittest.mock import MagicMock, patch

from core.repository.layout_repository import LayoutRepository
from core.schemas.layout import ComponentCreate, LayoutCreate, PageCreate, SectionCreate


class TestLayoutRepository(unittest.TestCase):
    def setUp(self) -> None:
        self.mock_conn = MagicMock()
        self.repo = LayoutRepository(self.mock_conn)
        self.mock_session = (
            self.mock_conn.driver.session.return_value.__enter__.return_value
        )

    def test_create_page_and_hierarchy(self) -> None:
        """[POSITIVE] Repository menyimpan Page, Section, dan Component ke Neo4j."""
        page_data = PageCreate(
            slug="repo-test",
            title="Repo Title",
            sections=[
                SectionCreate(
                    name="S1",
                    sortOrder=1,
                    layout=LayoutCreate(type="L1", cssClasses="C1"),
                    components=[
                        ComponentCreate(name="C1", sortOrder=1, cssClasses="CC1")
                    ],
                )
            ],
        )

        # Mock get_page_by_slug to avoid recursive call loop in test
        with patch.object(self.repo, "get_page_by_slug") as mock_get:
            self.repo.create_page(page_data)
            self.assertTrue(self.mock_session.run.called)
            mock_get.assert_called_once_with("repo-test")

    def test_get_page_by_slug_not_found(self) -> None:
        """[NEGATIVE] Mengembalikan None jika kueri tidak menghasilkan baris."""
        self.mock_session.run.return_value.single.return_value = None
        result = self.repo.get_page_by_slug("none")
        self.assertIsNone(result)

    def test_get_page_by_slug_success(self) -> None:
        """[POSITIVE] Mengambil data Page dan Section dari hasil kueri Neo4j."""
        mock_result = MagicMock()
        mock_result.id = 1
        mock_result.__getitem__.side_effect = lambda k: {"slug": "s1", "title": "T1"}[k]

        self.mock_session.run.return_value.single.return_value = {
            "p": mock_result,
            "sections": [
                {
                    "id": "1",
                    "name": "Sec1",
                    "sortOrder": 1,
                    "isActive": True,
                    "layout": {"id": "2", "type": "T1", "cssClasses": ""},
                    "components": [
                        {
                            "id": "3",
                            "name": "Comp1",
                            "sortOrder": 1,
                            "cssClasses": "",
                            "items": [],
                        }
                    ],
                }
            ],
        }

        result = self.repo.get_page_by_slug("s1")
        self.assertEqual(result.slug, "s1")
        self.assertEqual(len(result.sections), 1)

    def test_delete_page(self) -> None:
        """[POSITIVE] Menjalankan query detasemen hapus."""
        result = self.repo.delete_page("old-slug")
        self.assertTrue(result)
        self.assertTrue(self.mock_session.run.called)

    def test_check_sort_order_exists(self) -> None:
        """[POSITIVE] Mengecek keberadaan sortOrder di DB."""
        self.mock_session.run.return_value.single.return_value = {"exists": True}
        result = self.repo.check_sort_order_exists("p1", 1, "Section")
        self.assertTrue(result)


if __name__ == "__main__":
    unittest.main()
