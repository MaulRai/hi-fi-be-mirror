from fastapi.testclient import TestClient

from core.schemas.layout import MultiItemSection
from core.services.layout_service import get_layout_service
from main import app


def test_list_page_sections_success():
    class FakeService:
        def list_page_sections(self, page_slug: str):
            if page_slug != "home":
                raise ValueError("Page 'not-home' tidak ditemukan.")

            return [
                MultiItemSection.model_validate(
                    {
                        "id": "123",
                        "name": "Featured",
                        "type": "MULTI_ITEM",
                        "layout": {"type": "GRID", "rowLength": 1},
                        "sortOrder": 1,
                        "isActive": True,
                    }
                )
            ]

    # override
    app.dependency_overrides[get_layout_service] = lambda: FakeService()
    client = TestClient(app)

    # test success
    r = client.get("/v1/layout/page/home/section")
    assert r.status_code == 200
    j = r.json()
    assert isinstance(j, list)
    assert len(j) == 1
    assert j[0]["name"] == "Featured"

    # test failure
    r_err = client.get("/v1/layout/page/not-home/section")
    assert r_err.status_code == 404
    assert r_err.json()["detail"] == "Page 'not-home' tidak ditemukan."

    app.dependency_overrides.clear()
