from core.repository.layout_repository import LayoutRepository
from core.schemas.layout import PageResponse


class FakeConn:
    def __init__(self, res):
        self._res = res

    def execute_query(self, query, params=()):
        return self._res


def test_list_pages_returns_pages():
    data = [{"slug": "home", "title": "Home Page", "metadata": {"k": "v"}}]
    repo = LayoutRepository(connection=FakeConn(data))
    pages = repo.list_pages()
    assert isinstance(pages, list)
    assert len(pages) == 1
    p = pages[0]
    assert isinstance(p, PageResponse)
    assert p.slug == "home"
    assert p.title == "Home Page"
    assert p.metadata == {"k": "v"}


def test_list_pages_empty_returns_empty():
    repo = LayoutRepository(connection=FakeConn([]))
    pages = repo.list_pages()
    assert pages == []
