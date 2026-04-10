import os
from typing import Any, Dict, List, Optional

import psycopg2
from dotenv import load_dotenv
from psycopg2.extras import RealDictCursor

load_dotenv()


class PostgresConnection:
    def __init__(self) -> None:
        conn_string = os.getenv("CONNSTRING")
        if not conn_string:
            raise ValueError(
                "Environment variable CONNSTRING wajib diisi untuk PostgreSQL"
            )

        # Resolving path ke sertifikat secara dinamis (SCRUM-212)
        # Menjamin koneksi SSL tetap jalan meskipun path di tiap laptop berbeda
        try:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            project_root = os.path.dirname(os.path.dirname(current_dir))
            cert_path = os.path.join(project_root, "certs", "ca.pem")

            # Jika file sertifikat ada dan belum tertulis di CONNSTRING, tambahkan otomatis
            if os.path.exists(cert_path) and "sslrootcert" not in conn_string:
                prefix = "&" if "?" in conn_string else "?"
                conn_string += f"{prefix}sslrootcert={cert_path}"

            self._connection = psycopg2.connect(
                conn_string, cursor_factory=RealDictCursor
            )
        except Exception as e:
            raise ConnectionError(f"Gagal connect ke PostgreSQL: {str(e)}") from e

        self._create_tables_if_not_exists()

    def _create_tables_if_not_exists(self) -> None:
        """Initialize tables for SCRUM-208 Universal Layout Management."""
        tables_query = """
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
        with self._connection.cursor() as cursor:
            cursor.execute(query, params)
            if commit:
                self._connection.commit()

            # If the query was fetching something, return it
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
