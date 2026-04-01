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
