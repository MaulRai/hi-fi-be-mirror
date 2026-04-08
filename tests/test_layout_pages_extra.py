import logging

from fastapi.testclient import TestClient

from core.schemas.layout import PageCreate, PageResponse
from core.services.layout_service import LayoutService, get_layout_service
from main import app


def test_service_list_pages_returns_pages():
    class FakeRepo:
        def list_pages(self):
            return [
                PageResponse.model_validate(
                    {
                        "id": "home",
                        "slug": "home",
                        "title": "Home",
                        "metadata": {},
                        "sections": [],
                    }
                )
            ]

    class FakeSearch:
        pass

    svc = LayoutService(repository=FakeRepo(), search_service=FakeSearch())
    pages = svc.list_pages()
    assert isinstance(pages, list)
    assert len(pages) == 1
    assert pages[0].slug == "home"


def test_create_layout_page_embedding_failure_logs(caplog):
    # repository returns a page successfully
    class FakeRepo:
        def create_page(self, page_data: PageCreate):
            return PageResponse.model_validate(
                {
                    "id": page_data.slug,
                    "slug": page_data.slug,
                    "title": page_data.title,
                    "metadata": page_data.metadata,
                    "sections": [],
                }
            )

    # search service raises when generating embedding but provides sync method
    class BrokenEmbeddings:
        def embed_query(self, q):
            raise RuntimeError("embedding failed")

    class FakeSearch:
        def _get_embeddings(self):
            return BrokenEmbeddings()

        def sync_layout_page(self, slug: str, title: str):
            return None

    svc = LayoutService(repository=FakeRepo(), search_service=FakeSearch())

    caplog.set_level(logging.WARNING)
    page_in = PageCreate.model_validate({"slug": "x", "title": "t", "metadata": {}})
    resp = svc.create_layout_page(page_in)

    assert resp.slug == "x"
    # ensure the warning about embedding failure was logged
    assert any(
        "SearchService embedding failed" in r.getMessage() for r in caplog.records
    )


def test_router_list_pages_endpoint_override_dependency():
    # fake service that will be injected via dependency override
    class FakeService:
        def list_pages(self):
            return [
                PageResponse.model_validate(
                    {
                        "id": "a",
                        "slug": "a",
                        "title": "A",
                        "metadata": {},
                        "sections": [],
                    }
                )
            ]

    app.dependency_overrides[get_layout_service] = lambda: FakeService()

    client = TestClient(app)
    r = client.get("/v1/layout/page")
    assert r.status_code == 200
    j = r.json()
    assert isinstance(j, list)
    assert j[0]["slug"] == "a"

    # cleanup
    app.dependency_overrides.clear()
