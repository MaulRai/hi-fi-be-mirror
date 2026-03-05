# ruff: noqa: E501

from unittest.mock import MagicMock

import pytest

from core.database import neo4j_connection as neo4j_module


class TestNeo4jConnection:
    def test_init_requires_required_env(self, monkeypatch):
        monkeypatch.setenv("NEO4J_URI", "")
        monkeypatch.setenv("NEO4J_USERNAME", "")
        monkeypatch.setenv("NEO4J_PASSWORD", "")

        with pytest.raises(ValueError):
            neo4j_module.Neo4jConnection()

    def test_init_success_uses_env_and_default_db(self, monkeypatch):
        fake_driver = MagicMock()

        monkeypatch.setenv("NEO4J_URI", "bolt://localhost:7687")
        monkeypatch.setenv("NEO4J_USERNAME", "neo4j")
        monkeypatch.setenv("NEO4J_PASSWORD", "secret")
        monkeypatch.delenv("NEO4J_DATABASE", raising=False)
        monkeypatch.setattr(
            neo4j_module.GraphDatabase, "driver", MagicMock(return_value=fake_driver)
        )

        conn = neo4j_module.Neo4jConnection()

        assert conn.database == "8318ff14"
        neo4j_module.GraphDatabase.driver.assert_called_once_with(
            "bolt://localhost:7687", auth=("neo4j", "secret")
        )

    def test_run_query_returns_record_data(self, monkeypatch):
        fake_record_1 = MagicMock()
        fake_record_1.data.return_value = {"name": "A"}
        fake_record_2 = MagicMock()
        fake_record_2.data.return_value = {"name": "B"}

        fake_session_ctx = MagicMock()
        fake_session = MagicMock()
        fake_session_ctx.__enter__.return_value = fake_session
        fake_session.run.return_value = [fake_record_1, fake_record_2]

        fake_driver = MagicMock()
        fake_driver.session.return_value = fake_session_ctx

        monkeypatch.setenv("NEO4J_URI", "bolt://localhost:7687")
        monkeypatch.setenv("NEO4J_USERNAME", "neo4j")
        monkeypatch.setenv("NEO4J_PASSWORD", "secret")
        monkeypatch.setenv("NEO4J_DATABASE", "custom_db")
        monkeypatch.setattr(
            neo4j_module.GraphDatabase, "driver", MagicMock(return_value=fake_driver)
        )

        conn = neo4j_module.Neo4jConnection()
        rows = conn.run_query("MATCH (n) RETURN n", {"k": 1})

        assert rows == [{"name": "A"}, {"name": "B"}]
        fake_driver.session.assert_called_once_with(database="custom_db")
        fake_session.run.assert_called_once_with("MATCH (n) RETURN n", {"k": 1})

    def test_get_neo4j_connection_singleton(self, monkeypatch):
        monkeypatch.setattr(
            neo4j_module,
            "Neo4jConnection",
            MagicMock(side_effect=[MagicMock(), MagicMock()]),
        )
        monkeypatch.setattr(neo4j_module, "_neo4j_connection", None)

        first = neo4j_module.get_neo4j_connection()
        second = neo4j_module.get_neo4j_connection()

        assert first is second
        assert neo4j_module.Neo4jConnection.call_count == 1

    def test_close_calls_driver_close(self, monkeypatch):
        fake_driver = MagicMock()

        monkeypatch.setenv("NEO4J_URI", "bolt://localhost:7687")
        monkeypatch.setenv("NEO4J_USERNAME", "neo4j")
        monkeypatch.setenv("NEO4J_PASSWORD", "secret")
        monkeypatch.setattr(
            neo4j_module.GraphDatabase, "driver", MagicMock(return_value=fake_driver)
        )

        conn = neo4j_module.Neo4jConnection()
        conn.close()

        fake_driver.close.assert_called_once()
