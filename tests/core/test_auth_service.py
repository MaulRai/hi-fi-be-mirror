from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import pytest
from argon2 import PasswordHasher

from core.services.auth_service import (
    AuthInvalidCredentialsError,
    AuthRateLimitError,
    AuthService,
    AuthTokenError,
)


def _build_service_with_repo(repo: MagicMock) -> AuthService:
    service = AuthService(db=MagicMock())
    service.repository = repo
    return service


def test_login_success_returns_token_and_user():
    repo = MagicMock()
    repo.get_recent_failed_attempt_summary.return_value = {
        "failed_count": 0,
        "latest_attempted_at": None,
    }
    repo.get_user_by_email.return_value = {
        "id": 7,
        "email": "admin@example.com",
        "password_hash": PasswordHasher().hash("Admin123!ChangeMe"),
        "role": "admin",
    }
    repo.clear_recent_failed_attempts.return_value = None

    service = _build_service_with_repo(repo)
    service._build_token = MagicMock(return_value="token-123")

    response = service.login("admin@example.com", "Admin123!ChangeMe")

    assert response.success is True
    assert response.token == "token-123"
    assert response.user.id == 7
    assert response.user.email == "admin@example.com"
    assert response.user.role == "admin"
    repo.clear_recent_failed_attempts.assert_called_once()


def test_login_invalid_credentials_returns_remaining_attempts():
    repo = MagicMock()
    repo.get_recent_failed_attempt_summary.return_value = {
        "failed_count": 1,
        "latest_attempted_at": None,
    }
    repo.get_user_by_email.return_value = {
        "id": 7,
        "email": "admin@example.com",
        "password_hash": PasswordHasher().hash("CorrectPassword!"),
        "role": "admin",
    }

    service = _build_service_with_repo(repo)

    with pytest.raises(AuthInvalidCredentialsError) as exc_info:
        service.login("admin@example.com", "WrongPassword!")

    assert exc_info.value.remaining_attempts == 1
    assert repo.record_failed_attempt.called


def test_login_rate_limit_blocks_after_three_failures():
    repo = MagicMock()
    repo.get_recent_failed_attempt_summary.return_value = {
        "failed_count": 3,
        "latest_attempted_at": datetime.now(UTC) - timedelta(seconds=10),
    }

    service = _build_service_with_repo(repo)

    with pytest.raises(AuthRateLimitError) as exc_info:
        service.login("admin@example.com", "WrongPassword!")

    assert exc_info.value.retry_after_seconds > 0
    assert exc_info.value.retry_after_seconds <= 60
    repo.get_user_by_email.assert_not_called()


def test_verify_token_returns_current_user():
    repo = MagicMock()
    repo.get_user_by_id.return_value = {
        "id": 7,
        "email": "admin@example.com",
        "password_hash": "unused",
        "role": "admin",
    }

    service = _build_service_with_repo(repo)
    service._decode_token = MagicMock(return_value={"sub": "7"})

    response = service.verify_token("token-123")

    assert response.success is True
    assert response.user.id == 7
    assert response.user.email == "admin@example.com"


def test_login_with_unregistered_email():
    repo = MagicMock()
    repo.get_recent_failed_attempt_summary.return_value = {
        "failed_count": 0,
        "latest_attempted_at": None,
    }
    repo.get_user_by_email.return_value = None

    service = _build_service_with_repo(repo)

    with pytest.raises(AuthInvalidCredentialsError) as exc_info:
        service.login("unknown@example.com", "password")

    assert exc_info.value.remaining_attempts == 2
    repo.record_failed_attempt.assert_called_once()


def test_verify_token_with_missing_user():
    repo = MagicMock()
    repo.get_user_by_id.return_value = None

    service = _build_service_with_repo(repo)
    service._decode_token = MagicMock(return_value={"sub": "7"})

    with pytest.raises(AuthTokenError) as exc_info:
        service.verify_token("token-123")

    assert exc_info.value.message == "Token tidak valid atau sudah kedaluwarsa."


def test_decode_token_invalid_jwt():
    import jwt as jwt_lib

    repo = MagicMock()
    service = _build_service_with_repo(repo)

    with pytest.raises(AuthTokenError) as exc_info:
        service._decode_token("invalid.token.here")

    assert exc_info.value.message == "Token tidak valid atau sudah kedaluwarsa."


def test_decode_token_invalid_type():
    import jwt as jwt_lib

    repo = MagicMock()
    service = _build_service_with_repo(repo)

    # Create a valid JWT with type != "access"
    payload = {
        "sub": "7",
        "email": "test@example.com",
        "role": "admin",
        "type": "refresh",  # Invalid type
        "iat": int(datetime.now(UTC).timestamp()),
        "exp": int((datetime.now(UTC) + timedelta(hours=1)).timestamp()),
        "jti": "test-jti",
    }
    token = jwt_lib.encode(payload, service.token_secret, algorithm="HS256")

    with pytest.raises(AuthTokenError) as exc_info:
        service._decode_token(token)

    assert exc_info.value.message == "Token tidak valid atau sudah kedaluwarsa."


def test_logout_success():
    repo = MagicMock()
    service = _build_service_with_repo(repo)
    service._decode_token = MagicMock(return_value={"sub": "7"})

    response = service.logout("token-123")

    assert response.success is True
    assert response.message == "Logout berhasil."
    service._decode_token.assert_called_once_with("token-123")


def test_login_with_invalid_password():
    repo = MagicMock()
    repo.get_recent_failed_attempt_summary.return_value = {
        "failed_count": 0,
        "latest_attempted_at": None,
    }
    repo.get_user_by_email.return_value = {
        "id": 7,
        "email": "admin@example.com",
        "password_hash": PasswordHasher().hash("CorrectPassword!"),
        "role": "admin",
    }

    service = _build_service_with_repo(repo)

    with pytest.raises(AuthInvalidCredentialsError) as exc_info:
        service.login("admin@example.com", "WrongPassword!")

    assert exc_info.value.remaining_attempts == 2
    repo.record_failed_attempt.assert_called_once()


def test_normalize_email():
    result = AuthService._normalize_email("  Admin@EXAMPLE.COM  ")
    assert result == "admin@example.com"


def test_hash_password():
    service = AuthService(db=MagicMock())
    hashed = service.generate_password_hash("TestPassword123!")
    assert hashed != "TestPassword123!"
    assert service._verify_password("TestPassword123!", hashed)
    assert not service._verify_password("WrongPassword!", hashed)
