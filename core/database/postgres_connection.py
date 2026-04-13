import os
from typing import Any, Dict, List, Optional

import psycopg2
from dotenv import load_dotenv
from psycopg2.extras import RealDictCursor

load_dotenv()


class PostgresConnection:
    def __init__(self) -> None:
        self._conn_string = os.getenv("CONNSTRING")
        if not self._conn_string:
            raise ValueError(
                "Environment variable CONNSTRING wajib diisi untuk PostgreSQL"
            )

        # Resolving path ke sertifikat secara dinamis (SCRUM-212)
        current_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(os.path.dirname(current_dir))
        cert_path = os.path.join(project_root, "certs", "ca.pem")

        if os.path.exists(cert_path) and "sslrootcert" not in self._conn_string:
            prefix = "&" if "?" in self._conn_string else "?"
            self._conn_string += f"{prefix}sslrootcert={cert_path}"

        self._connection = None
        self._connect()
        self._create_tables_if_not_exists()

    def _connect(self) -> None:
        """Establishes or re-establishes the database connection."""
        try:
            self._connection = psycopg2.connect(
                self._conn_string, cursor_factory=RealDictCursor
            )
        except Exception as e:
            raise ConnectionError(f"Gagal connect ke PostgreSQL: {str(e)}") from e

    def _create_tables_if_not_exists(self) -> None:
        """Initialize tables for SCRUM-208 Universal Layout Management."""
        tables_query = """
        CREATE EXTENSION IF NOT EXISTS citext;
        CREATE EXTENSION IF NOT EXISTS pgcrypto;

        CREATE TABLE IF NOT EXISTS pages (
            slug TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            metadata JSONB DEFAULT '{}'::jsonb
        );
        CREATE TABLE IF NOT EXISTS sections (
            id SERIAL PRIMARY KEY,
            page_slug TEXT REFERENCES pages(slug) ON DELETE CASCADE,
            name TEXT NOT NULL,
            sort_order INTEGER NOT NULL,
            is_active BOOLEAN DEFAULT TRUE
        );
        CREATE TABLE IF NOT EXISTS layouts (
            id SERIAL PRIMARY KEY,
            section_id INTEGER REFERENCES sections(id) ON DELETE CASCADE,
            type TEXT NOT NULL,
            css_classes TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS components (
            id SERIAL PRIMARY KEY,
            section_id INTEGER REFERENCES sections(id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            sort_order INTEGER NOT NULL,
            css_classes TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS items (
            id SERIAL PRIMARY KEY,
            section_id INTEGER REFERENCES sections(id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0,
            attribute JSONB DEFAULT '{}'::jsonb
        );
        CREATE TABLE IF NOT EXISTS fields (
            id SERIAL PRIMARY KEY,
            item_id INTEGER REFERENCES items(id) ON DELETE CASCADE,
            key TEXT NOT NULL,
            value TEXT NOT NULL,
            type TEXT DEFAULT 'text'
        );

        -- Compatibility migration for existing items table.
        ALTER TABLE items
            ADD COLUMN IF NOT EXISTS section_id INTEGER REFERENCES sections(id) ON DELETE CASCADE;
        ALTER TABLE items
            ADD COLUMN IF NOT EXISTS name TEXT;
        ALTER TABLE items
            ADD COLUMN IF NOT EXISTS sort_order INTEGER NOT NULL DEFAULT 0;
        ALTER TABLE items
            ADD COLUMN IF NOT EXISTS attribute JSONB DEFAULT '{}'::jsonb;
        CREATE TABLE IF NOT EXISTS chatbot_configs (
            id SERIAL PRIMARY KEY,
            key TEXT UNIQUE NOT NULL,
            value TEXT NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS quick_prompts (
            id SERIAL PRIMARY KEY,
            text TEXT NOT NULL,
            position INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS chatbot_logs (
            id SERIAL PRIMARY KEY,
            timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
            session_id VARCHAR(255) NOT NULL,
            client_ip VARCHAR(255) NOT NULL,
            query TEXT NOT NULL,
            status VARCHAR(50) NOT NULL,
            response_time_ms FLOAT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS users (
            id BIGSERIAL PRIMARY KEY,
            email CITEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'admin',
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS login_attempts (
            id BIGSERIAL PRIMARY KEY,
            attempted_email CITEXT NOT NULL,
            attempted_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
            success BOOLEAN NOT NULL DEFAULT FALSE,
            ip_address INET,
            user_id BIGINT REFERENCES users(id) ON DELETE SET NULL,
            failure_reason TEXT
        );
        ALTER TABLE IF EXISTS users
            ALTER COLUMN email TYPE CITEXT,
            ADD COLUMN IF NOT EXISTS role TEXT,
            ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT TRUE,
            ADD COLUMN IF NOT EXISTS created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
            ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP;
        ALTER TABLE IF EXISTS login_attempts
            ADD COLUMN IF NOT EXISTS attempted_email CITEXT,
            ADD COLUMN IF NOT EXISTS attempted_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
            ADD COLUMN IF NOT EXISTS success BOOLEAN NOT NULL DEFAULT FALSE,
            ADD COLUMN IF NOT EXISTS ip_address INET,
            ADD COLUMN IF NOT EXISTS user_id BIGINT,
            ADD COLUMN IF NOT EXISTS failure_reason TEXT;

        UPDATE login_attempts
        SET attempted_email = email
        WHERE attempted_email IS NULL
          AND email IS NOT NULL;

        UPDATE login_attempts
        SET ip_address = NULLIF(client_ip, '')::inet
        WHERE ip_address IS NULL
          AND client_ip IS NOT NULL;

        CREATE INDEX IF NOT EXISTS idx_login_attempts_email_time
            ON login_attempts (attempted_email, attempted_at DESC);
        CREATE INDEX IF NOT EXISTS idx_login_attempts_user_time
            ON login_attempts (user_id, attempted_at DESC);
        """
        self.execute_query(tables_query)

        # Ensure NOT NULL constraint on name for already-existing tables.
        self.execute_query(
            "UPDATE items SET name = COALESCE(name, title, 'untitled') WHERE name IS NULL"
        )
        self.execute_query("ALTER TABLE items ALTER COLUMN name SET NOT NULL")

    @property
    def connection(self) -> Any:
        return self._connection

    def execute_query(
        self, query: str, params: Optional[tuple] = None, commit: bool = True
    ) -> List[Dict[str, Any]]:
        # Auto-reconnect jika koneksi terputus (SCRUM-216)
        if self._connection is None or self._connection.closed > 0:
            self._connect()

        assert self._connection is not None  # nosec B101
        try:
            with self._connection.cursor() as cursor:
                cursor.execute(query, params)
                if commit:
                    self._connection.commit()

                if cursor.description:
                    return [dict(row) for row in cursor.fetchall()]
                return []
        except (psycopg2.OperationalError, psycopg2.InterfaceError):
            # Jika gagal karena koneksi tiba-tiba mati, coba connect sekali lagi
            self._connect()
            assert self._connection is not None  # nosec B101
            with self._connection.cursor() as cursor:
                cursor.execute(query, params)
                if commit:
                    self._connection.commit()
                if cursor.description:
                    return [dict(row) for row in cursor.fetchall()]
                return []

    def close(self) -> None:
        if self._connection:
            self._connection.close()


_pg_connection: Optional[PostgresConnection] = None


def get_pg_connection() -> PostgresConnection:
    global _pg_connection
    if _pg_connection is None:
        _pg_connection = PostgresConnection()
    return _pg_connection
