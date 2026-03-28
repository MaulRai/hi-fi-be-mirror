from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from main import app


@patch("main.get_search_service")
def test_home_endpoint(mock_search):
    """[POSITIVE] Mengetes endpoint root /."""
    mock_search.return_value = MagicMock()
    with TestClient(app) as client:
        response = client.get("/")
        assert response.status_code == 200
        assert response.json() == {"status": "test doang"}


@patch("main.get_search_service")
def test_health_endpoint(mock_search):
    """[POSITIVE] Mengetes endpoint health check."""
    mock_search.return_value = MagicMock()
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"
        assert "timestamp" in response.json()


@patch("main.get_search_service")
def test_lifespan_startup_warmup(mock_get_search_service):
    """[POSITIVE] Verifikasi bahwa lifespan memanggil warmup saat startup."""
    mock_service = MagicMock()
    mock_get_search_service.return_value = mock_service

    # Using TestClient as a context manager triggers the lifespan
    with TestClient(app):
        # Memastikan warmup dipanggil tepat saat startup
        mock_service.warmup.assert_called_once()
