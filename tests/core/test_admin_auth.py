from unittest.mock import patch

import pytest
from fastapi import HTTPException

from core.middleware.admin_auth import verify_admin


class TestVerifyAdminPositive:
    def test_valid_admin_key_passes(self):
        with patch("core.middleware.admin_auth.ADMIN_API_KEY", "secret-key-123"):
            result = verify_admin(x_admin_key="secret-key-123")
            assert result is True


class TestVerifyAdminNegative:
    def test_missing_header_returns_401(self):
        """Header X-Admin-Key tidak dikirim sama sekali."""
        with patch("core.middleware.admin_auth.ADMIN_API_KEY", "secret-key-123"):
            with pytest.raises(HTTPException) as exc_info:
                verify_admin(x_admin_key="")
            assert exc_info.value.status_code == 401

    def test_wrong_key_returns_403(self):
        """Header dikirim tapi key-nya salah."""
        with patch("core.middleware.admin_auth.ADMIN_API_KEY", "secret-key-123"):
            with pytest.raises(HTTPException) as exc_info:
                verify_admin(x_admin_key="wrong-key")
            assert exc_info.value.status_code == 403

    def test_empty_key_returns_401(self):
        """Header dikirim tapi isinya kosong."""
        with patch("core.middleware.admin_auth.ADMIN_API_KEY", "secret-key-123"):
            with pytest.raises(HTTPException) as exc_info:
                verify_admin(x_admin_key="   ")
            assert exc_info.value.status_code == 401


class TestVerifyAdminCornerCases:
    def test_key_with_whitespace_trimmed(self):
        """Key yang dikirim memiliki spasi di awal/akhir, harus tetap valid."""
        with patch("core.middleware.admin_auth.ADMIN_API_KEY", "secret-key-123"):
            result = verify_admin(x_admin_key="  secret-key-123  ")
            assert result is True

    def test_env_key_not_set_returns_503(self):
        """Jika ADMIN_API_KEY belum di-set di environment, tolak dengan 503."""
        with patch("core.middleware.admin_auth.ADMIN_API_KEY", None):
            with pytest.raises(HTTPException) as exc_info:
                verify_admin(x_admin_key="any-key")
            assert exc_info.value.status_code == 503

    def test_env_key_empty_string_returns_503(self):
        """Jika ADMIN_API_KEY di-set tapi kosong, tolak dengan 503."""
        with patch("core.middleware.admin_auth.ADMIN_API_KEY", ""):
            with pytest.raises(HTTPException) as exc_info:
                verify_admin(x_admin_key="any-key")
            assert exc_info.value.status_code == 503

    def test_key_is_case_sensitive(self):
        """Key harus case-sensitive, 'Secret' != 'secret'."""
        with patch("core.middleware.admin_auth.ADMIN_API_KEY", "Secret-Key"):
            with pytest.raises(HTTPException) as exc_info:
                verify_admin(x_admin_key="secret-key")
            assert exc_info.value.status_code == 403
