import os
import unittest
from unittest.mock import MagicMock, patch

import psycopg2

from core.database.postgres_connection import PostgresConnection, get_pg_connection


class TestPostgresConnection(unittest.TestCase):
    @patch("core.database.postgres_connection.psycopg2.connect")
    @patch.dict(os.environ, {"CONNSTRING": "fake_conn_string"})
    def test_init_success(self, mock_connect):
        """Test success initialization and table creation."""
        mock_conn_instance = MagicMock()
        mock_conn_instance.closed = 0
        mock_connect.return_value = mock_conn_instance

        pg = PostgresConnection()

        mock_connect.assert_called_once()
        self.assertEqual(pg.connection, mock_conn_instance)
        # Verify execute_query was called for create_tables
        self.assertTrue(mock_conn_instance.cursor.called)

    @patch.dict(os.environ, clear=True)
    def test_init_missing_env(self):
        """Test missing env param raises ValueError."""
        with self.assertRaises(ValueError):
            PostgresConnection()

    @patch("core.database.postgres_connection.psycopg2.connect")
    @patch.dict(os.environ, {"CONNSTRING": "fake"})
    def test_init_connection_error(self, mock_connect):
        """Test database connection exception."""
        mock_connect.side_effect = psycopg2.OperationalError("db error")
        with self.assertRaises(ConnectionError):
            PostgresConnection()

    @patch("core.database.postgres_connection.psycopg2.connect")
    @patch.dict(os.environ, {"CONNSTRING": "fake"})
    def test_execute_query_with_results(self, mock_connect):
        """Test query execution returning results."""
        mock_conn_instance = MagicMock()
        mock_conn_instance.closed = 0
        mock_cursor = MagicMock()
        mock_conn_instance.cursor.return_value.__enter__.return_value = mock_cursor
        mock_cursor.description = True
        mock_cursor.fetchall.return_value = [{"id": 1}]

        mock_connect.return_value = mock_conn_instance

        pg = PostgresConnection()
        res = pg.execute_query("SELECT 1")
        self.assertEqual(res, [{"id": 1}])
        mock_conn_instance.commit.assert_called()

    @patch("core.database.postgres_connection.psycopg2.connect")
    @patch.dict(os.environ, {"CONNSTRING": "fake"})
    def test_execute_query_no_results(self, mock_connect):
        """Test query execution with no returned results."""
        mock_conn_instance = MagicMock()
        mock_conn_instance.closed = 0
        mock_cursor = MagicMock()
        mock_conn_instance.cursor.return_value.__enter__.return_value = mock_cursor
        mock_cursor.description = False

        mock_connect.return_value = mock_conn_instance

        pg = PostgresConnection()
        mock_conn_instance.commit.reset_mock()

        res = pg.execute_query("UPDATE x SET y=1", commit=False)
        self.assertEqual(res, [])
        mock_conn_instance.commit.assert_not_called()

    @patch("core.database.postgres_connection.psycopg2.connect")
    @patch.dict(os.environ, {"CONNSTRING": "fake"})
    def test_close_connection(self, mock_connect):
        """Test closing connection."""
        mock_conn_instance = MagicMock()
        mock_conn_instance.closed = 0
        mock_connect.return_value = mock_conn_instance
        pg = PostgresConnection()
        pg.close()
        mock_conn_instance.close.assert_called_once()

    @patch("core.database.postgres_connection.PostgresConnection")
    def test_get_pg_connection_singleton(self, mock_pg):
        """Test singleton behavior of get_pg_connection."""
        mock_pg.return_value = MagicMock()

        import core.database.postgres_connection as pg_conn_module

        pg_conn_module._pg_connection = None

        conn1 = get_pg_connection()
        conn2 = get_pg_connection()

        self.assertIs(conn1, conn2)
        mock_pg.assert_called_once()

    @patch("core.database.postgres_connection.psycopg2.connect")
    @patch.dict(os.environ, {"CONNSTRING": "fake"})
    def test_execute_query_reconnect_on_closed(self, mock_connect):
        """Test auto-reconnect when connection is closed."""
        mock_conn_instance = MagicMock()
        mock_conn_instance.closed = 1  # Simulated closed

        # Second connect returns a live one
        mock_live_conn = MagicMock()
        mock_live_conn.closed = 0
        mock_connect.side_effect = [mock_conn_instance, mock_live_conn]

        pg = PostgresConnection()
        pg.execute_query("SELECT 1")

        # Should be called twice: once in __init__, once in execute_query
        self.assertEqual(mock_connect.call_count, 2)

    @patch("core.database.postgres_connection.psycopg2.connect")
    @patch.dict(os.environ, {"CONNSTRING": "fake"})
    def test_execute_query_retry_on_error(self, mock_connect):
        """Test retry logic when OperationalError occurs."""
        mock_conn_instance = MagicMock()
        mock_conn_instance.closed = 0

        # Simulate success for __init__'s 3 calls, then error, then success for retry
        mock_cursor = MagicMock()
        mock_cursor.execute.side_effect = [
            MagicMock(),
            MagicMock(),
            MagicMock(),  # For __init__
            psycopg2.OperationalError("lost"),  # For pg.execute_query (fail)
            MagicMock(),  # For pg.execute_query (retry success)
        ]
        mock_conn_instance.cursor.return_value.__enter__.return_value = mock_cursor

        mock_connect.return_value = mock_conn_instance

        pg = PostgresConnection()
        pg.execute_query("SELECT 1")

        # Should attempt to connect again after OperationalError
        self.assertEqual(mock_connect.call_count, 2)

    @patch("core.database.postgres_connection.psycopg2.connect")
    @patch.dict(os.environ, {"CONNSTRING": "fake"})
    def test_execute_query_retry_no_results(self, mock_connect):
        """Test retry logic when OperationalError occurs and result is empty."""
        mock_conn_instance = MagicMock()
        mock_conn_instance.closed = 0

        mock_cursor = MagicMock()
        # 3 successes for __init__, 1 fail for test call, 1 success for retry (no results)
        mock_cursor.execute.side_effect = [
            MagicMock(),
            MagicMock(),
            MagicMock(),
            psycopg2.OperationalError("lost"),
            MagicMock(),
        ]
        mock_cursor.description = None  # No results
        mock_conn_instance.cursor.return_value.__enter__.return_value = mock_cursor

        mock_connect.return_value = mock_conn_instance

        pg = PostgresConnection()
        res = pg.execute_query("UPDATE x SET y=1")

        self.assertEqual(res, [])
        self.assertEqual(mock_connect.call_count, 2)
