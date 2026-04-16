from types import SimpleNamespace

from core.services.layout_service import LayoutService


def test_get_layout_page_populates_items_and_active_sections():
    # Prepare fake repository with expected methods
    expected_items = [{"id": "i1", "title": "Item 1"}]

    class FakeRepo:
        def get_page_by_slug(self, slug: str):
            # return a simple mutable object representing the page
            return SimpleNamespace(slug=slug, sections=None)

        def list_sections(self, slug: str):
            # Return one active section that already has an 'items' attribute
            sec = SimpleNamespace(id=123, is_active=True, items=[])
            return [sec]

        def list_items(self, section_id: str):
            assert section_id == "123"
            return expected_items

    fake_repo = FakeRepo()
    fake_search = SimpleNamespace()

    svc = LayoutService(repository=fake_repo, search_service=fake_search)

    # valid slug according to InputValidator
    slug = "valid-slug"
    page = svc.get_layout_page(slug)

    assert page is not None
    assert isinstance(page.sections, list)
    assert len(page.sections) == 1
    sec = page.sections[0]
    # items should be populated from repository.list_items
    assert sec.items == expected_items
