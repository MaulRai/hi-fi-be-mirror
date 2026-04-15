from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from core.database.postgres_connection import PostgresConnection
from core.services.chatbot_log_service import ChatbotLogService


@pytest.fixture
def mock_db():
    return MagicMock(spec=PostgresConnection)


@pytest.fixture
def service(mock_db):
    return ChatbotLogService(db=mock_db)


class TestChatbotLogServiceExportGenerator:
    """
    Test suite for SCRUM-224: Database-driven Log Export with Generator.
    This follows the RED stage of TDD.
    """

    def test_export_generator_uses_between_query(self, service, mock_db):
        """Positive Case: Memastikan kueri SQL menggunakan BETWEEN dan rentang tanggal yang benar."""
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = datetime(2026, 1, 31, tzinfo=timezone.utc)

        # Moking return value for execute_query (empty list for now)
        mock_db.execute_query.return_value = []

        # Trigger generator (exhaust it)
        list(service.export_generator(start_date=start, end_date=end, fmt="csv"))

        # Verify SQL
        args, _ = mock_db.execute_query.call_args
        sql = args[0].upper()
        params = args[1]

        assert "BETWEEN" in sql
        assert "TIMESTAMP" in sql
        assert start in params
        assert end in params

    def test_export_generator_csv_format(self, service, mock_db):
        """Positive Case: Memastikan generator menghasilkan baris-baris CSV yang valid."""
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = datetime(2026, 1, 31, tzinfo=timezone.utc)

        mock_db.execute_query.return_value = [
            {
                "timestamp": datetime(2026, 1, 15, tzinfo=timezone.utc),
                "session_id": "s-123",
                "client_ip": "127.0.0.1",
                "query": "halo",
                "status": "success",
                "response_time_ms": 150.0,
            }
        ]

        chunks = list(
            service.export_generator(start_date=start, end_date=end, fmt="csv")
        )

        # First chunk should be header
        assert (
            "timestamp,session_id,client_ip,query,status,response_time_ms" in chunks[0]
        )
        # Second chunk should be data
        assert "s-123" in chunks[1]
        assert "halo" in chunks[1]

    def test_export_generator_json_format(self, service, mock_db):
        """Positive Case: Memastikan generator menghasilkan array JSON yang valid."""
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = datetime(2026, 1, 31, tzinfo=timezone.utc)

        mock_db.execute_query.return_value = [
            {
                "timestamp": datetime(2026, 1, 15, tzinfo=timezone.utc),
                "session_id": "s1",
                "client_ip": "ip",
                "query": "q",
                "status": "success",
                "response_time_ms": 1.0,
            },
            {
                "timestamp": datetime(2026, 1, 16, tzinfo=timezone.utc),
                "session_id": "s2",
                "client_ip": "ip",
                "query": "q2",
                "status": "success",
                "response_time_ms": 2.0,
            },
        ]

        chunks = list(
            service.export_generator(start_date=start, end_date=end, fmt="json")
        )

        # JSON generator should start with '[', follow with objects, and end with ']'
        assert chunks[0] == "["
        assert '"session_id": "s1"' in chunks[1]
        assert chunks[-1] == "]"

    def test_export_generator_invalid_range_order(self, service):
        """Negative Case: Sistem melempar error jika start_date > end_date."""
        start = datetime(2026, 12, 31, tzinfo=timezone.utc)
        end = datetime(2026, 1, 1, tzinfo=timezone.utc)

        with pytest.raises(ValueError, match="tertukar"):
            list(service.export_generator(start_date=start, end_date=end, fmt="csv"))

    def test_export_generator_empty_data(self, service, mock_db):
        """Corner Case: Jika data kosong, tetap menghasilkan header (CSV) atau [] (JSON)."""
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = datetime(2026, 1, 31, tzinfo=timezone.utc)
        mock_db.execute_query.return_value = []

        # CSV case
        csv_chunks = list(
            service.export_generator(start_date=start, end_date=end, fmt="csv")
        )
        assert len(csv_chunks) == 1  # Just header
        assert "timestamp" in csv_chunks[0]

        # JSON case
        json_chunks = list(
            service.export_generator(start_date=start, end_date=end, fmt="json")
        )
        assert json_chunks == ["[", "]"]

    def test_export_generator_invalid_format(self, service):
        """Negative Case: Sistem melempar error jika format bukan csv atau json."""
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = datetime(2026, 1, 31, tzinfo=timezone.utc)
        with pytest.raises(ValueError, match="tidak didukung"):
            list(service.export_generator(start_date=start, end_date=end, fmt="xml"))
