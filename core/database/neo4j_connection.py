import os
from typing import Any

from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv()


class Neo4jConnection:
    def __init__(self) -> None:
        uri = os.getenv("NEO4J_URI", "")
        username = os.getenv("NEO4J_USERNAME", "")
        password = os.getenv("NEO4J_PASSWORD", "")
        database = os.getenv("NEO4J_DATABASE", "8318ff14")

        if not uri or not username or not password:
<<<<<<< HEAD
            raise ValueError(
                "NEO4J_URI, NEO4J_USERNAME, dan NEO4J_PASSWORD wajib diisi"
            )
=======
            raise ValueError("NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD wajib diisi")
>>>>>>> 11c153935b9f1c29d2327c89d6da981c5d6a1df1

        self._database = database
        self._driver = GraphDatabase.driver(uri, auth=(username, password))

    @property
    def database(self) -> str:
        return self._database

<<<<<<< HEAD
    def run_query(
        self, query: str, params: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
=======
    def run_query(self, query: str, params: dict[str, Any] |
                   None = None) -> list[dict[str, Any]]:
>>>>>>> 11c153935b9f1c29d2327c89d6da981c5d6a1df1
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
