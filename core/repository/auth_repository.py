from __future__ import annotations

from typing import Any, Dict

from core.database.postgres_connection import PostgresConnection


class AuthRepository:
    def __init__(self, connection: PostgresConnection) -> None:
        self.connection = connection

    def get_user_by_email(self, email: str) -> Dict[str, Any] | None:
        rows = self.connection.execute_query(
            "SELECT id, email, password_hash, role FROM users WHERE email = %s LIMIT 1",
            (email,),
        )
        return rows[0] if rows else None

    def get_user_by_id(self, user_id: int) -> Dict[str, Any] | None:
        rows = self.connection.execute_query(
            "SELECT id, email, password_hash, role FROM users WHERE id = %s LIMIT 1",
            (user_id,),
        )
        return rows[0] if rows else None

    def get_recent_failed_attempt_summary(
        self, email: str, window_seconds: int
    ) -> Dict[str, Any]:
        rows = self.connection.execute_query(
            """
            SELECT
                COUNT(*)::int AS failed_count,
                MAX(attempted_at) AS latest_attempted_at
            FROM login_attempts
                        WHERE attempted_email = %s
              AND success = FALSE
              AND attempted_at >= (CURRENT_TIMESTAMP - (%s * INTERVAL '1 second'))
            """,
            (email, window_seconds),
        )
        if not rows:
            return {"failed_count": 0, "latest_attempted_at": None}
        return rows[0]

    def record_failed_attempt(
        self,
        email: str,
        *,
        client_ip: str | None = None,
        user_id: int | None = None,
        failure_reason: str | None = None,
    ) -> None:
        self.connection.execute_query(
            """
            INSERT INTO login_attempts (attempted_email, success, ip_address, user_id, failure_reason)
            VALUES (%s, FALSE, %s, %s, %s)
            """,
            (email, client_ip, user_id, failure_reason),
        )

    def clear_recent_failed_attempts(self, email: str, window_seconds: int) -> None:
        self.connection.execute_query(
            """
            DELETE FROM login_attempts
                        WHERE attempted_email = %s
              AND success = FALSE
              AND attempted_at >= (CURRENT_TIMESTAMP - (%s * INTERVAL '1 second'))
            """,
            (email, window_seconds),
        )
