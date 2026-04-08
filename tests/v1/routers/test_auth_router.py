from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from core.schemas.auth import (
    AuthUser,
    LoginSuccessResponse,
    LogoutResponse,
    VerifyResponse,
)
from core.services.auth_service import (
    AuthInvalidCredentialsError,
    AuthRateLimitError,
    AuthTokenError,
)
from main import app
from v1.routers.auth import get_auth_service


@patch("main.get_search_service")
def test_auth_login_success(mock_search_service):
    mock_search_service.return_value = MagicMock()
    mock_service = MagicMock()
    mock_service.login.return_value = LoginSuccessResponse(
        success=True,
        token="token-123",
        user=AuthUser(id=7, email="admin@example.com", role="admin"),
    )

    app.dependency_overrides[get_auth_service] = lambda: mock_service
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/auth/login",
                json={"email": "admin@example.com", "password": "Admin123!ChangeMe"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["token"] == "token-123"


@patch("main.get_search_service")
def test_auth_login_invalid_credentials(mock_search_service):
    mock_search_service.return_value = MagicMock()
    mock_service = MagicMock()

    mock_service.login.side_effect = AuthInvalidCredentialsError(
        "Email atau password salah.",
        remaining_attempts=2,
    )

    app.dependency_overrides[get_auth_service] = lambda: mock_service
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/auth/login",
                json={"email": "admin@example.com", "password": "wrong"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 401
    assert response.json()["message"] == "Email atau password salah."
    assert response.json()["remainingAttempts"] == 2


@patch("main.get_search_service")
def test_auth_login_rate_limited(mock_search_service):
    mock_search_service.return_value = MagicMock()
    mock_service = MagicMock()

    mock_service.login.side_effect = AuthRateLimitError(
        "Terlalu banyak percobaan login. Coba lagi nanti.",
        retry_after_seconds=45,
    )

    app.dependency_overrides[get_auth_service] = lambda: mock_service
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/auth/login",
                json={"email": "admin@example.com", "password": "wrong"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 429
    assert (
        response.json()["message"] == "Terlalu banyak percobaan login. Coba lagi nanti."
    )
    assert response.json()["retryAfterSeconds"] == 45


@patch("main.get_search_service")
def test_auth_verify_success(mock_search_service):
    mock_search_service.return_value = MagicMock()
    mock_service = MagicMock()
    mock_service.verify_token.return_value = VerifyResponse(
        success=True,
        user=AuthUser(id=7, email="admin@example.com", role="admin"),
    )

    app.dependency_overrides[get_auth_service] = lambda: mock_service
    try:
        with TestClient(app) as client:
            response = client.get(
                "/api/auth/verify",
                headers={"Authorization": "Bearer token-123"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["user"]["email"] == "admin@example.com"


@patch("main.get_search_service")
def test_auth_logout_success(mock_search_service):
    mock_search_service.return_value = MagicMock()
    mock_service = MagicMock()
    mock_service.logout.return_value = LogoutResponse(
        success=True,
        message="Logout berhasil.",
    )

    app.dependency_overrides[get_auth_service] = lambda: mock_service
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/auth/logout",
                headers={"Authorization": "Bearer token-123"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["success"] is True


@patch("main.get_search_service")
def test_auth_verify_with_invalid_token(mock_search_service):
    mock_search_service.return_value = MagicMock()
    mock_service = MagicMock()
    from core.services.auth_service import AuthTokenError

    mock_service.verify_token.side_effect = AuthTokenError(
        "Token tidak valid atau sudah kedaluwarsa."
    )

    app.dependency_overrides[get_auth_service] = lambda: mock_service
    try:
        with TestClient(app) as client:
            response = client.get(
                "/api/auth/verify",
                headers={"Authorization": "Bearer invalid-token"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 401
    assert response.json()["message"] == "Token tidak valid atau sudah kedaluwarsa."


@patch("main.get_search_service")
def test_auth_logout_with_invalid_token(mock_search_service):
    mock_search_service.return_value = MagicMock()
    mock_service = MagicMock()
    from core.services.auth_service import AuthTokenError

    mock_service.logout.side_effect = AuthTokenError(
        "Token tidak valid atau sudah kedaluwarsa."
    )

    app.dependency_overrides[get_auth_service] = lambda: mock_service
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/auth/logout",
                headers={"Authorization": "Bearer invalid-token"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 401
    assert response.json()["message"] == "Token tidak valid atau sudah kedaluwarsa."


@patch("main.get_search_service")
def test_auth_verify_without_authorization_header(mock_search_service):
    mock_search_service.return_value = MagicMock()
    mock_service = MagicMock()

    app.dependency_overrides[get_auth_service] = lambda: mock_service
    try:
        with TestClient(app) as client:
            response = client.get("/api/auth/verify")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 401
    assert "Authorization header wajib diisi" in response.json()["detail"]


@patch("main.get_search_service")
def test_auth_logout_without_authorization_header(mock_search_service):
    mock_search_service.return_value = MagicMock()
    mock_service = MagicMock()

    app.dependency_overrides[get_auth_service] = lambda: mock_service
    try:
        with TestClient(app) as client:
            response = client.post("/api/auth/logout")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 401
    assert "Authorization header wajib diisi" in response.json()["detail"]


@patch("main.get_search_service")
def test_auth_verify_with_invalid_bearer_format(mock_search_service):
    mock_search_service.return_value = MagicMock()
    mock_service = MagicMock()

    app.dependency_overrides[get_auth_service] = lambda: mock_service
    try:
        with TestClient(app) as client:
            response = client.get(
                "/api/auth/verify",
                headers={"Authorization": "InvalidFormat token"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 401
    assert "Bearer token tidak valid" in response.json()["detail"]


@patch("main.get_search_service")
def test_auth_logout_with_invalid_bearer_format(mock_search_service):
    mock_search_service.return_value = MagicMock()
    mock_service = MagicMock()

    app.dependency_overrides[get_auth_service] = lambda: mock_service
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/auth/logout",
                headers={"Authorization": "InvalidFormat token"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 401
    assert "Bearer token tidak valid" in response.json()["detail"]
