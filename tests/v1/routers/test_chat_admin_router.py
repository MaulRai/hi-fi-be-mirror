"""Unit tests for Chat Admin Router — SCRUM-183."""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from core.middleware.admin_auth import verify_admin
from core.schemas.admin import (
    LogExportResponse,
    LogListResponse,
    ToggleStatusResponse,
)
from main import app
from v1.routers.chat_admin import get_log_service, get_toggle_service

client = TestClient(app)

# Mock service instances
mock_toggle_svc = MagicMock()
mock_log_svc = MagicMock()


@pytest.fixture(autouse=True)
def setup_dependencies():
    """Setup dependency overrides for services and auth."""
    app.dependency_overrides[verify_admin] = lambda: True
    app.dependency_overrides[get_toggle_service] = lambda: mock_toggle_svc
    app.dependency_overrides[get_log_service] = lambda: mock_log_svc
    yield
    app.dependency_overrides.clear()


# ──────────────────────────────────────────────
# Toggle Endpoints
# ──────────────────────────────────────────────
class TestAdminToggleEndpoints:
    def test_toggle_chat_success(self):
        now = datetime.now(timezone.utc)
        mock_toggle_svc.toggle.return_value = ToggleStatusResponse(
            enabled=False, toggled_at=now
        )

        response = client.post("/api/v1/chat/admin/toggle", json={"enabled": False})

        assert response.status_code == 200
        assert response.json()["enabled"] is False
        mock_toggle_svc.toggle.assert_called_once_with(enabled=False)

    def test_get_toggle_status_success(self):
        now = datetime.now(timezone.utc)
        mock_toggle_svc.get_status.return_value = ToggleStatusResponse(
            enabled=True, toggled_at=now
        )

        response = client.get("/api/v1/chat/admin/status")

        assert response.status_code == 200
        assert response.json()["enabled"] is True
        mock_toggle_svc.get_status.assert_called_once()


# ──────────────────────────────────────────────
# Logging Endpoints
# ──────────────────────────────────────────────
class TestAdminLogEndpoints:
    def test_get_logs_paginated_success(self):
        mock_log_svc.get_logs.return_value = LogListResponse(
            logs=[], total=0, page=1, limit=10
        )

        response = client.get("/api/v1/chat/admin/logs?page=1&limit=10")

        assert response.status_code == 200
        assert response.json()["total"] == 0
        mock_log_svc.get_logs.assert_called_once_with(page=1, limit=10)

    def test_export_logs_success_csv(self):
        mock_log_svc.export.return_value = LogExportResponse(
            filename="test.csv", content="data", total_records=1
        )

        response = client.get(
            "/api/v1/chat/admin/logs/export?start_date=2026-01-01T00:00:00Z&end_date=2026-01-02T00:00:00Z&format=csv"
        )

        assert response.status_code == 200
        assert response.json()["filename"] == "test.csv"
        mock_log_svc.export.assert_called_once()

    def test_export_logs_invalid_format(self):
        # Validation handled by LogExportRequest schema in router Depends
        response = client.get(
            "/api/v1/chat/admin/logs/export?start_date=2026-01-01T00:00:00Z&end_date=2026-01-02T00:00:00Z&format=xml"
        )
        assert response.status_code == 422


# ──────────────────────────────────────────────
# Coverage Support (Direct Function Calls)
# ──────────────────────────────────────────────
class TestAdminRouterServiceGetters:
    def test_get_services_directly(self):
        """Panggil langsung untuk 100% coverage (karena di-override di test lain)."""
        from core.services.chatbot_log_service import ChatbotLogService
        from core.services.chatbot_toggle_service import ChatbotToggleService

        assert isinstance(get_toggle_service(), ChatbotToggleService)
        assert isinstance(get_log_service(), ChatbotLogService)


# ──────────────────────────────────────────────
# Authentication Check (Integration)
# ──────────────────────────────────────────────
class TestAdminAuthIntegration:
    def test_endpoint_fails_without_auth_header(self):
        # Clear specific override to test real auth dependency
        del app.dependency_overrides[verify_admin]

        with patch("core.middleware.admin_auth.ADMIN_API_KEY", "secret-123"):
            response = client.get("/api/v1/chat/admin/status")
            assert response.status_code == 401
            assert "header" in response.json()["detail"].lower()

        # Restore override for other tests
        app.dependency_overrides[verify_admin] = lambda: True
