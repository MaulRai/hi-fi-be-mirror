# ruff: noqa: E501

from unittest.mock import MagicMock

import pytest

from core.database import neo4j_connection as neo4j_module


class TestNeo4jConnection:
    def test_connect_fail_when_env_missing(self, monkeypatch):
        """Test manually triggering _connect without env to ensure coverage."""
        conn = neo4j_module.Neo4jConnection.__new__(neo4j_module.Neo4jConnection)
        conn._uri = ""
        conn._username = ""
        conn._password = ""
        conn._driver = None

        # This will normally be caught in __init__, but calling _connect manually
        # with empty fields will bypass GraphDatabase.driver and just work unless we mock it.
        # However, our goal was to hit the raise ValueError in __init__ too.
        monkeypatch.delenv("NEO4J_URI", raising=False)
        with pytest.raises(ValueError):
            neo4j_module.Neo4jConnection()

    def test_connect_driver_exception(self, monkeypatch):
        """Test handling of unexpected exception during driver creation."""
        monkeypatch.setenv("NEO4J_URI", "bolt://localhost:7687")
        monkeypatch.setenv("NEO4J_USERNAME", "neo4j")
        monkeypatch.setenv("NEO4J_PASSWORD", "secret")

        with monkeypatch.context() as m:
            m.setattr(
                neo4j_module.GraphDatabase,
                "driver",
                MagicMock(side_effect=Exception("Boom")),
            )
            with pytest.raises(ConnectionError) as exc:
                neo4j_module.Neo4jConnection()
            assert "Gagal connect ke Neo4j" in str(exc.value)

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

    def test_run_query_reconnect_on_error(self, monkeypatch):
        from neo4j.exceptions import ServiceUnavailable

        fake_driver = MagicMock()
        fake_session_ctx = MagicMock()
        fake_session = MagicMock()
        fake_session_ctx.__enter__.return_value = fake_session

        # First call fails, second succeeds
        fake_session.run.side_effect = [
            ServiceUnavailable("lost"),
            [{"record": "data"}],
        ]
        fake_driver.session.return_value = fake_session_ctx

        monkeypatch.setenv("NEO4J_URI", "bolt://localhost:7687")
        monkeypatch.setenv("NEO4J_USERNAME", "neo4j")
        monkeypatch.setenv("NEO4J_PASSWORD", "secret")
        monkeypatch.setattr(
            neo4j_module.GraphDatabase, "driver", MagicMock(return_value=fake_driver)
        )

        conn = neo4j_module.Neo4jConnection()

        # Mock record data for the second call
        fake_record = MagicMock()
        fake_record.data.return_value = {"record": "data"}
        fake_session.run.side_effect = [ServiceUnavailable("lost"), [fake_record]]

        rows = conn.run_query("MATCH (n) RETURN n")

        assert rows == [{"record": "data"}]
        # Should create driver twice (init + reconnect)
        assert neo4j_module.GraphDatabase.driver.call_count == 2
