from unittest.mock import MagicMock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.schemas.layout import ArticleSection, GridLayout, PageResponse
from v1.routers.layout import get_layout_service, router

# Mocking return data
MOCK_PAGE_RESPONSE = PageResponse(
    id="node-123",
    slug="test-page",
    title="Test Page",
    metadata={"author": "Unit Test"},
    sections=[
        ArticleSection(
            id="sec-1",
            name="Section 1",
            sortOrder=1,
            isActive=True,
            body="Isi konten router",
            layout=GridLayout(rowLength=1, cssClasses="bg-red"),
            components=[],
        )
    ],
)


def _make_client(mock_service: MagicMock) -> TestClient:
    app = FastAPI()
    # No prefix needed here since it is already in APIRouter definition
    app.include_router(router)
    app.dependency_overrides[get_layout_service] = lambda: mock_service
    # Mock verify_admin to always pass for layout tests
    from core.middleware.admin_auth import verify_admin

    app.dependency_overrides[verify_admin] = lambda: True
    return TestClient(app)


def test_create_page_endpoint():
    mock_service = MagicMock()
    mock_service.create_layout_page.return_value = MOCK_PAGE_RESPONSE
    client = _make_client(mock_service)

    payload = {"slug": "test-page", "title": "Test Page", "sections": []}
    response = client.post("/v1/layout/page", json=payload)

    assert response.status_code == 200
    assert response.json()["slug"] == "test-page"
    mock_service.create_layout_page.assert_called_once()


def test_get_page_endpoint_success():
    mock_service = MagicMock()
    mock_service.get_layout_page.return_value = MOCK_PAGE_RESPONSE
    client = _make_client(mock_service)

    response = client.get("/v1/layout/page/test-page")

    assert response.status_code == 200
    assert response.json()["slug"] == "test-page"
    mock_service.get_layout_page.assert_called_once_with("test-page")


def test_get_page_endpoint_not_found():
    mock_service = MagicMock()
    mock_service.get_layout_page.return_value = None
    client = _make_client(mock_service)

    response = client.get("/v1/layout/page/none")

    assert response.status_code == 404
    assert "tidak ditemukan" in response.json()["detail"]


def test_delete_page_endpoint_success():
    mock_service = MagicMock()
    mock_service.delete_layout_page.return_value = True
    client = _make_client(mock_service)

    response = client.delete("/v1/layout/page/test-page")

    assert response.status_code == 200
    assert response.json()["message"] == "Page berhasil dihapus"


def test_delete_page_endpoint_fail():
    mock_service = MagicMock()
    mock_service.delete_layout_page.return_value = False
    client = _make_client(mock_service)

    response = client.delete("/v1/layout/page/none")

    assert response.status_code == 400
    assert "Gagal menghapus" in response.json()["detail"]


def test_create_page_validation_error_duplicate_sort():
    mock_service = MagicMock()
    mock_service.create_layout_page.side_effect = ValueError("Duplikat sortOrder")
    client = _make_client(mock_service)

    payload = {"slug": "error", "title": "Error", "sections": []}
    response = client.post("/v1/layout/page", json=payload)

    assert response.status_code == 400
    assert "Duplikat sortOrder" in response.json()["detail"]


def test_create_page_section_success():
    mock_service = MagicMock()
    from core.schemas.layout import GridLayout, MultiItemSection, FieldConfig

    mock_section = MultiItemSection(
        name="New Event Section",
        type="MULTI_ITEM",
        layout=GridLayout(rowLength=3),
        picture=FieldConfig.OPTIONAL,
        link=FieldConfig.MANDATORY,
    )
    mock_service.create_section.return_value = mock_section
    client = _make_client(mock_service)

    payload = {
        "name": "New Event Section",
        "type": "MULTI_ITEM",
        "layout": {"type": "GRID", "rowLength": 3},
        "picture": "OPTIONAL",
        "link": "MANDATORY",
    }

    response = client.post("/v1/layout/page/test-page/section", json=payload)

    assert response.status_code == 200
    assert response.json()["name"] == "New Event Section"
    assert response.json()["picture"] == "OPTIONAL"
    assert response.json()["link"] == "MANDATORY"


def test_create_page_section_not_found():
    mock_service = MagicMock()
    mock_service.create_section.side_effect = ValueError("Page 'none' tidak ditemukan.")
    client = _make_client(mock_service)

    payload = {
        "name": "New Event Section",
        "type": "MULTI_ITEM",
        "layout": {"type": "GRID", "rowLength": 3},
    }

    response = client.post("/v1/layout/page/none/section", json=payload)
    assert response.status_code == 404
    assert "tidak ditemukan" in response.json()["detail"]


def test_get_page_section_success():
    mock_service = MagicMock()
    from core.schemas.layout import GridLayout, MultiItemSection, FieldConfig

    mock_section = MultiItemSection(
        name="Found Section",
        type="MULTI_ITEM",
        layout=GridLayout(rowLength=2),
        picture=FieldConfig.NONE,
    )
    mock_service.get_section.return_value = mock_section
    client = _make_client(mock_service)

    response = client.get("/v1/layout/page/test-page/section/sec-1")

    assert response.status_code == 200
    assert response.json()["name"] == "Found Section"
    assert response.json()["picture"] == "NONE"


def test_get_page_section_not_found():
    mock_service = MagicMock()
    mock_service.get_section.return_value = None
    client = _make_client(mock_service)

    response = client.get("/v1/layout/page/test-page/section/sec-999")

    assert response.status_code == 404
    assert "Section tidak ditemukan" in response.json()["detail"]


def test_delete_page_section_success():
    mock_service = MagicMock()
    mock_service.delete_section.return_value = True
    client = _make_client(mock_service)

    response = client.delete("/v1/layout/page/test-page/section/sec-1")

    assert response.status_code == 200
    assert response.json()["message"] == "Section berhasil dihapus"


def test_delete_page_section_fail():
    mock_service = MagicMock()
    mock_service.delete_section.return_value = False
    client = _make_client(mock_service)

    response = client.delete("/v1/layout/page/test-page/section/none")

    assert response.status_code == 400
    assert "Gagal menghapus section" in response.json()["detail"]


def test_create_section_item_success():
    mock_service = MagicMock()
    mock_service.create_item.return_value = {
        "id": 1,
        "name": "Item One",
        "sortOrder": 1,
        "attribute": {"label": "New"},
        "sectionId": 10,
    }
    client = _make_client(mock_service)

    payload = {
        "name": "Item One",
        "sortOrder": 1,
        "attribute": {"label": "New"},
        "sectionId": 10,
    }
    response = client.post("/v1/layout/page/test-page/section/10/item", json=payload)

    assert response.status_code == 200
    assert response.json()["name"] == "Item One"


def test_create_section_item_validation_error():
    mock_service = MagicMock()
    mock_service.create_item.side_effect = ValueError("sectionId mismatch")
    client = _make_client(mock_service)

    payload = {
        "name": "Item Invalid",
        "sortOrder": 1,
        "attribute": {},
        "sectionId": 12,
    }
    response = client.post("/v1/layout/page/test-page/section/10/item", json=payload)

    assert response.status_code == 400
    assert "mismatch" in response.json()["detail"]


def test_list_section_items_success():
    mock_service = MagicMock()
    mock_service.list_items.return_value = [
        {
            "id": 1,
            "name": "Item One",
            "sortOrder": 1,
            "attribute": {"x": 1},
            "sectionId": 10,
        }
    ]
    client = _make_client(mock_service)

    response = client.get("/v1/layout/page/test-page/section/10/item")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["sectionId"] == 10


def test_list_section_items_section_not_found():
    mock_service = MagicMock()
    mock_service.list_items.side_effect = ValueError("Section tidak ditemukan.")
    client = _make_client(mock_service)

    response = client.get("/v1/layout/page/test-page/section/404/item")

    assert response.status_code == 404
    assert "tidak ditemukan" in response.json()["detail"]


def test_get_section_item_success():
    mock_service = MagicMock()
    mock_service.get_item.return_value = {
        "id": 2,
        "name": "Item Two",
        "sortOrder": 2,
        "attribute": {},
        "sectionId": 10,
    }
    client = _make_client(mock_service)

    response = client.get("/v1/layout/page/test-page/section/10/item/2")

    assert response.status_code == 200
    assert response.json()["id"] == 2


def test_get_section_item_not_found():
    mock_service = MagicMock()
    mock_service.get_item.return_value = None
    client = _make_client(mock_service)

    response = client.get("/v1/layout/page/test-page/section/10/item/999")

    assert response.status_code == 404
    assert "Item tidak ditemukan" in response.json()["detail"]


def test_delete_section_item_success():
    mock_service = MagicMock()
    mock_service.delete_item.return_value = True
    client = _make_client(mock_service)

    response = client.delete("/v1/layout/page/test-page/section/10/item/1")

    assert response.status_code == 200
    assert response.json()["message"] == "Item berhasil dihapus"


def test_delete_section_item_section_not_found():
    mock_service = MagicMock()
    mock_service.delete_item.side_effect = ValueError("Section tidak ditemukan.")
    client = _make_client(mock_service)

    response = client.delete("/v1/layout/page/test-page/section/404/item/1")

    assert response.status_code == 404
    assert "tidak ditemukan" in response.json()["detail"]


def test_delete_section_item_fail_not_deleted():
    mock_service = MagicMock()
    mock_service.delete_item.return_value = False
    client = _make_client(mock_service)

    response = client.delete("/v1/layout/page/test-page/section/10/item/999")

    assert response.status_code == 400
    assert "Gagal menghapus item" in response.json()["detail"]
