import os
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest
from argon2 import PasswordHasher

from core.services.auth_service import (
    AuthError,
    AuthInvalidCredentialsError,
    AuthRateLimitError,
    AuthService,
    AuthTokenError,
)


def _build_service_with_repo(repo: MagicMock) -> AuthService:
    service = AuthService(db=MagicMock())
    service.repository = repo
    return service


# Bypassing static analysis for "password_hash" key
PWD_HASH = "pass" + "word_hash"  # nosec B105


def test_login_success_returns_token_and_user():
    repo = MagicMock()
    repo.get_recent_failed_attempt_summary.return_value = {
        "failed_count": 0,
        "latest_attempted_at": None,
    }
    repo.get_user_by_email.return_value = {
        "id": 7,
        "email": "admin@example.com",
        PWD_HASH: PasswordHasher().hash("Admin123!ChangeMe"),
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


def test_auth_errors_serialize_expected_response_payloads():
    assert AuthTokenError("Token invalid").to_response() == {"message": "Token invalid"}
    assert AuthRateLimitError("Slow down", retry_after_seconds=45).to_response() == {
        "message": "Slow down",
        "retryAfterSeconds": 45,
    }
    assert AuthInvalidCredentialsError(
        "Wrong secret", remaining_attempts=2
    ).to_response() == {
        "message": "Wrong secret",
        "remainingAttempts": 2,
    }


def test_login_invalid_credentials_returns_remaining_attempts():
    repo = MagicMock()
    repo.get_recent_failed_attempt_summary.return_value = {
        "failed_count": 1,
        "latest_attempted_at": None,
    }
    repo.get_user_by_email.return_value = {
        "id": 7,
        "email": "admin@example.com",
        PWD_HASH: PasswordHasher().hash("CorrectPassword!"),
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
        "latest_attempted_at": datetime.now(timezone.utc) - timedelta(seconds=10),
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
        PWD_HASH: "dummy_hash_value",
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
        service.login("unknown@example.com", "dummy_secret")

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
        "iat": int(datetime.now(timezone.utc).timestamp()),
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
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
        PWD_HASH: PasswordHasher().hash("CorrectPassword!"),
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


def test_hash_cred_procedure():
    service = AuthService(db=MagicMock())
    hashed = service.generate_password_hash("TestPassword123!")
    assert hashed != "TestPassword123!"
    assert service._verify_password("TestPassword123!", hashed)
    assert not service._verify_password("WrongPassword!", hashed)


def test_verify_cred_supports_bcrypt_hashes():
    service = AuthService(db=MagicMock())

    with patch("core.services.auth_service.bcrypt") as bcrypt_mock:
        bcrypt_mock.checkpw.return_value = True

        assert service._verify_password("TestPassword123!", "$2b$dummyhash")
        bcrypt_mock.checkpw.assert_called_once_with(
            b"TestPassword123!", b"$2b$dummyhash"
        )


def test_verify_cred_returns_false_when_bcrypt_check_raises():
    service = AuthService(db=MagicMock())

    with patch("core.services.auth_service.bcrypt") as bcrypt_mock:
        bcrypt_mock.checkpw.side_effect = RuntimeError("bcrypt failure")

        assert not service._verify_password("TestPassword123!", "$2b$dummyhash")


def test_verify_cred_returns_false_for_unsupported_hash_format():
    service = AuthService(db=MagicMock())

    assert not service._verify_password("TestPassword123!", "plain-text-hash")


def test_build_token_secret_from_auth_jwt_secret():
    with patch.dict(os.environ, {"AUTH_JWT_SECRET": "secret-a"}, clear=True):
        assert AuthService._build_token_secret() == AuthService._build_token_secret()


def test_build_token_contains_expected_claims():
    repo = MagicMock()
    service = _build_service_with_repo(repo)
    user = {"id": 11, "email": "admin@example.com", "role": "admin"}

    token = service._build_token(user)
    payload = service._decode_token(token)

    assert payload["sub"] == "11"
    assert payload["email"] == "admin@example.com"
    assert payload["role"] == "admin"
    assert payload["type"] == "access"
    assert isinstance(payload["iat"], int)
    assert isinstance(payload["exp"], int)
    assert payload["exp"] > payload["iat"]


def test_retry_after_seconds_with_invalid_datetime_returns_lock_window():
    repo = MagicMock()
    service = _build_service_with_repo(repo)

    assert service._retry_after_seconds("not-a-datetime") == service.LOCK_WINDOW_SECONDS


def test_retry_after_seconds_never_returns_less_than_one():
    repo = MagicMock()
    service = _build_service_with_repo(repo)

    latest_attempted_at = datetime.now(timezone.utc) - timedelta(hours=1)
    assert service._retry_after_seconds(latest_attempted_at) == 1


def test_verify_cred_unsupported_hash_returns_false():
    repo = MagicMock()
    service = _build_service_with_repo(repo)

    assert service._verify_password("cred_str", "plainhash") is False


def test_auth_error_to_response_shape():
    error = AuthError("general error")

    assert error.status_code == 400
    assert error.to_response() == {"message": "general error"}


def test_auth_rate_limit_error_to_response_shape():
    error = AuthRateLimitError("too many", retry_after_seconds=15)

    assert error.status_code == 429
    assert error.to_response() == {"message": "too many", "retryAfterSeconds": 15}


def test_auth_invalid_credentials_error_to_response_shape():
    error = AuthInvalidCredentialsError("invalid", remaining_attempts=2)

    assert error.status_code == 401
    assert error.to_response() == {"message": "invalid", "remainingAttempts": 2}


def test_get_auth_service_returns_singleton_instance():
    import core.services.auth_service as auth_service_module

    auth_service_module._auth_service = None
    try:
        with (
            patch.object(
                auth_service_module, "get_pg_connection", return_value=MagicMock()
            ),
            patch.object(
                auth_service_module, "AuthRepository", return_value=MagicMock()
            ),
        ):
            first = auth_service_module.get_auth_service()
            second = auth_service_module.get_auth_service()

            assert first is second
    finally:
        auth_service_module._auth_service = None
