import unittest

from pydantic import ValidationError

from core.schemas.layout import (
    AccordionLayout,
    ArticleSection,
    BannerSection,
    CarouselLayout,
    GridLayout,
    ListLayout,
    MasonryLayout,
    MultiItemSection,
    PageResponse,
)


class TestLayoutInheritance(unittest.TestCase):
    # --- TEST LAYOUTS ---

    def test_grid_layout_positive(self):
        """[POSITIVE] GridLayout dengan rowLength positif harus valid."""
        layout = GridLayout(rowLength=3)
        self.assertEqual(layout.type, "GRID")
        self.assertEqual(layout.rowLength, 3)

    def test_grid_layout_negative_zero(self):
        """[NEGATIVE] GridLayout dengan rowLength 0 harus error."""
        with self.assertRaises(ValidationError):
            GridLayout(rowLength=0)

    def test_grid_layout_negative_negative(self):
        """[NEGATIVE] GridLayout dengan rowLength negatif harus error."""
        with self.assertRaises(ValidationError):
            GridLayout(rowLength=-1)

    def test_masonry_layout_positive(self):
        """[POSITIVE] MasonryLayout dengan rowLength positif harus valid."""
        layout = MasonryLayout(rowLength=4)
        self.assertEqual(layout.type, "MASONRY")

    def test_other_layouts(self):
        """[POSITIVE] Layout standar (CAROUSEL, LIST, ACCORDION) harus valid."""
        self.assertEqual(CarouselLayout().type, "CAROUSEL")
        self.assertEqual(ListLayout().type, "LIST")
        self.assertEqual(AccordionLayout().type, "ACCORDION")

    # --- TEST SECTIONS ---

    def test_banner_section_positive(self):
        """[POSITIVE] BannerSection dengan Picture harus valid."""
        section = BannerSection(
            title="Promo Banner",
            picture="https://example.com/banner.jpg",
            layout=CarouselLayout(),
        )
        self.assertEqual(section.type, "BANNER")
        self.assertEqual(section.picture, "https://example.com/banner.jpg")

    def test_banner_section_negative_empty_picture(self):
        """[NEGATIVE] BannerSection tanpa Picture harus error."""
        with self.assertRaises(ValidationError):
            BannerSection(title="No Picture", layout=CarouselLayout())

    def test_article_section_positive(self):
        """[POSITIVE] ArticleSection dengan Body harus valid."""
        section = ArticleSection(
            title="Berita Utama",
            body="Isi berita markdown...",
            picture="https://example.com/news.jpg",
            layout=ListLayout(),
        )
        self.assertEqual(section.type, "ARTICLE")

    def test_article_section_negative_empty_body(self):
        """[NEGATIVE] ArticleSection tanpa body harus error."""
        with self.assertRaises(ValidationError):
            ArticleSection(title="No Body", picture="url", layout=ListLayout())

    def test_multi_item_section_complex_fields(self):
        """[POSITIVE] MultiItemSection harus bisa menyimpan field kompleks (Location, Date)."""
        from core.schemas.layout import FieldConfig

        section = MultiItemSection(
            title="Agenda Event",
            location=FieldConfig.MANDATORY,
            date=FieldConfig.OPTIONAL,
            event_range=FieldConfig.NONE,
            layout=GridLayout(rowLength=2),
        )
        self.assertEqual(section.location, FieldConfig.MANDATORY)
        self.assertEqual(section.date, FieldConfig.OPTIONAL)

    # --- TEST POLYMORPHISM (DISCRIMINATOR) ---

    def test_page_response_polymorphism(self):
        """[POSITIVE] PageResponse harus bisa mendeteksi tipe section otomatis dari payload."""
        payload = {
            "id": "123",
            "slug": "test-page",
            "title": "Halaman Tes",
            "metadata": {},
            "sections": [
                {
                    "type": "BANNER",
                    "title": "Banner 1",
                    "picture": "url.jpg",
                    "layout": {"type": "CAROUSEL"},
                },
                {
                    "type": "ARTICLE",
                    "title": "News 1",
                    "body": "Isi konten",
                    "picture": "thumb.jpg",
                    "layout": {"type": "LIST"},
                },
                {
                    "type": "MULTI_ITEM",
                    "title": "Events",
                    "layout": {"type": "GRID", "rowLength": 2},
                },
            ],
        }
        page = PageResponse(**payload)
        self.assertIsInstance(page.sections[0], BannerSection)
        self.assertIsInstance(page.sections[1], ArticleSection)
        self.assertIsInstance(page.sections[2], MultiItemSection)
        self.assertIsInstance(page.sections[2].layout, GridLayout)
