import os
from typing import Any

from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv()


class Neo4jConnection:
    def __init__(self) -> None:
        self._uri = os.getenv("NEO4J_URI", "")
        self._username = os.getenv("NEO4J_USERNAME", "")
        self._password = os.getenv("NEO4J_PASSWORD", "")
        self._database = os.getenv("NEO4J_DATABASE", "8318ff14")

        if not self._uri or not self._username or not self._password:
            raise ValueError(
                "NEO4J_URI, NEO4J_USERNAME, dan NEO4J_PASSWORD wajib diisi"
            )

        self._driver: Any = None
        self._connect()

    def _connect(self) -> None:
        """Establishes or re-establishes the Neo4j driver connection."""
        print(f"DEBUG: Membuka koneksi baru ke Neo4j ({self._uri})...")
        try:
            if self._driver:
                self._driver.close()
            self._driver = GraphDatabase.driver(
                self._uri, auth=(self._username, self._password)
            )
        except Exception as e:
            raise ConnectionError(f"Gagal connect ke Neo4j: {str(e)}") from e

    @property
    def database(self) -> str:
        return self._database

    def run_query(
        self, query: str, params: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        from neo4j.exceptions import ServiceUnavailable, SessionExpired

        assert self._driver is not None  # nosec B101
        try:
            with self._driver.session(database=self._database) as session:
                result = session.run(query, params or {})
                return [record.data() for record in result]
        except (ServiceUnavailable, SessionExpired):
            # Jika koneksi putus (defunct), coba connect ulang satu kali
            print("DEBUG: Koneksi Neo4j pingsan, mencoba menyambung ulang...")
            self._connect()
            assert self._driver is not None  # nosec B101
            with self._driver.session(database=self._database) as session:
                result = session.run(query, params or {})
                return [record.data() for record in result]

    def close(self) -> None:
        self._driver.close()


_neo4j_connection: Neo4jConnection | None = None


def get_neo4j_connection() -> Neo4jConnection:
    global _neo4j_connection
    if _neo4j_connection is None:
        _neo4j_connection = Neo4jConnection()
    return _neo4j_connection
