from __future__ import annotations

import hashlib
import math
import os
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHash, VerifyMismatchError

from core.database.postgres_connection import PostgresConnection, get_pg_connection
from core.repository.auth_repository import AuthRepository
from core.schemas.auth import (
    AuthUser,
    LoginSuccessResponse,
    LogoutResponse,
    VerifyResponse,
)

try:
    import bcrypt  # type: ignore
except Exception:  # pragma: no cover - optional dependency path
    bcrypt = None  # type: ignore


class AuthError(Exception):
    status_code = 400

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message

    def to_response(self) -> dict[str, Any]:
        return {"message": self.message}


class AuthRateLimitError(AuthError):
    status_code = 429

    def __init__(self, message: str, retry_after_seconds: int) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds

    def to_response(self) -> dict[str, Any]:
        return {
            "message": self.message,
            "retryAfterSeconds": self.retry_after_seconds,
        }


class AuthInvalidCredentialsError(AuthError):
    status_code = 401

    def __init__(self, message: str, remaining_attempts: int) -> None:
        super().__init__(message)
        self.remaining_attempts = remaining_attempts

    def to_response(self) -> dict[str, Any]:
        return {
            "message": self.message,
            "remainingAttempts": self.remaining_attempts,
        }


class AuthTokenError(AuthError):
    status_code = 401


class AuthService:
    MAX_FAILED_ATTEMPTS = 3
    LOCK_WINDOW_SECONDS = 60
    TOKEN_TTL_HOURS = 8
    TOKEN_ALGORITHM = "HS256"  # nosec B105
    INVALID_TOKEN_MESSAGE = "Token tidak valid atau sudah kedaluwarsa."  # nosec B105

    def __init__(self, db: PostgresConnection | None = None) -> None:
        self.db = db or get_pg_connection()
        self.repository = AuthRepository(self.db)
        self.password_hasher = PasswordHasher()
        self.token_secret = self._build_token_secret()

    @staticmethod
    def _normalize_email(email: str) -> str:
        return email.strip().lower()

    @staticmethod
    def _build_token_secret() -> str:
        raw_secret = (
            os.getenv("AUTH_JWT_SECRET")
            or os.getenv("JWT_SECRET")
            or os.getenv("ADMIN_API_KEY")
            or os.getenv("CONNSTRING")
            or "local-dev-secret"
        )
        return hashlib.sha256(raw_secret.encode("utf-8")).hexdigest()

    def _hash_password(self, password: str) -> str:
        return self.password_hasher.hash(password)

    def _verify_password(self, password: str, password_hash: str) -> bool:
        if password_hash.startswith("$argon2"):
            try:
                return self.password_hasher.verify(password_hash, password)
            except (InvalidHash, VerifyMismatchError):
                return False

        if password_hash.startswith("$2") and bcrypt is not None:
            try:
                return bcrypt.checkpw(
                    password.encode("utf-8"), password_hash.encode("utf-8")
                )
            except Exception:
                return False

        return False

    def _build_token(self, user: dict[str, Any]) -> str:
        issued_at = datetime.now(timezone.utc)
        expires_at = issued_at + timedelta(hours=self.TOKEN_TTL_HOURS)
        payload = {
            "sub": str(user["id"]),
            "email": user["email"],
            "role": user.get("role"),
            "type": "access",
            "iat": int(issued_at.timestamp()),
            "exp": int(expires_at.timestamp()),
            "jti": str(uuid4()),
        }
        return jwt.encode(payload, self.token_secret, algorithm=self.TOKEN_ALGORITHM)

    def _decode_token(self, token: str) -> dict[str, Any]:
        try:
            payload = jwt.decode(
                token,
                self.token_secret,
                algorithms=[self.TOKEN_ALGORITHM],
            )
        except jwt.PyJWTError as exc:
            raise AuthTokenError(self.INVALID_TOKEN_MESSAGE) from exc

        if payload.get("type") != "access":
            raise AuthTokenError(self.INVALID_TOKEN_MESSAGE)

        return payload

    def login(
        self,
        email: str,
        password: str,
        client_ip: str | None = None,
    ) -> LoginSuccessResponse:
        normalized_email = self._normalize_email(email)
        failed_summary = self.repository.get_recent_failed_attempt_summary(
            normalized_email,
            self.LOCK_WINDOW_SECONDS,
        )
        failed_count = int(failed_summary.get("failed_count") or 0)
        latest_attempted_at = failed_summary.get("latest_attempted_at")

        if failed_count >= self.MAX_FAILED_ATTEMPTS:
            retry_after_seconds = self._retry_after_seconds(latest_attempted_at)
            raise AuthRateLimitError(
                "Terlalu banyak percobaan login. Coba lagi nanti.",
                retry_after_seconds,
            )

        user = self.repository.get_user_by_email(normalized_email)
        if user is None:
            self.repository.record_failed_attempt(
                normalized_email,
                client_ip=client_ip,
                user_id=None,
                failure_reason="invalid_credentials",
            )
            remaining_attempts = max(0, self.MAX_FAILED_ATTEMPTS - (failed_count + 1))
            raise AuthInvalidCredentialsError(
                "Email atau password salah.",
                remaining_attempts,
            )

        if not self._verify_password(password, user["password_hash"]):
            self.repository.record_failed_attempt(
                normalized_email,
                client_ip=client_ip,
                user_id=user["id"],
                failure_reason="invalid_credentials",
            )
            remaining_attempts = max(0, self.MAX_FAILED_ATTEMPTS - (failed_count + 1))
            raise AuthInvalidCredentialsError(
                "Email atau password salah.",
                remaining_attempts,
            )

        self.repository.clear_recent_failed_attempts(
            normalized_email,
            self.LOCK_WINDOW_SECONDS,
        )

        token = self._build_token(user)
        response_user = AuthUser(
            id=int(user["id"]),
            email=user["email"],
            role=user.get("role"),
        )
        return LoginSuccessResponse(success=True, token=token, user=response_user)

    def verify_token(self, token: str) -> VerifyResponse:
        payload = self._decode_token(token)
        user_id = int(payload["sub"])
        user = self.repository.get_user_by_id(user_id)
        if not user:
            raise AuthTokenError(self.INVALID_TOKEN_MESSAGE)

        return VerifyResponse(
            success=True,
            user=AuthUser(
                id=int(user["id"]),
                email=user["email"],
                role=user.get("role"),
            ),
        )

    def logout(self, token: str) -> LogoutResponse:
        self._decode_token(token)
        return LogoutResponse(success=True, message="Logout berhasil.")

    def generate_password_hash(self, password: str) -> str:
        return self._hash_password(password)

    def _retry_after_seconds(self, latest_attempted_at: Any) -> int:
        if not isinstance(latest_attempted_at, datetime):
            return self.LOCK_WINDOW_SECONDS

        now = datetime.now(timezone.utc)
        retry_until = latest_attempted_at + timedelta(seconds=self.LOCK_WINDOW_SECONDS)
        remaining = math.ceil((retry_until - now).total_seconds())
        return max(1, remaining)


_auth_service: AuthService | None = None


def get_auth_service() -> AuthService:
    global _auth_service
    if _auth_service is None:
        _auth_service = AuthService()
    return _auth_service
