import io
import json
import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock, patch

from core.services.chatbot_log_service import ChatbotLogService
from core.database.postgres_connection import PostgresConnection


@pytest.fixture
def mock_db():
    db = MagicMock(spec=PostgresConnection)
    return db


@pytest.fixture
def service(mock_db):
    return ChatbotLogService(db=mock_db)


class TestChatbotLogServiceRecord:
    def test_record_inserts_into_db(self, service, mock_db):
        service.record(
            session_id="sess-001",
            client_ip="127.0.0.1",
            query="Apa itu Fasilkom?",
            status="success",
            response_time_ms=120.0,
        )
        mock_db.execute_query.assert_called_once()
        args, kwargs = mock_db.execute_query.call_args
        query, params = args[0], args[1]
        
        assert "INSERT INTO chatbot_logs" in query
        assert "sess-001" in params
        assert "Apa itu Fasilkom?" in params
        assert 120.0 in params

    def test_record_avoids_empty_query(self, service, mock_db):
        """Negatif: Query kosong dibatalkan."""
        with pytest.raises(ValueError, match="tidak boleh kosong"):
            service.record(
                session_id="sess-002",
                client_ip="127.0.0.1",
                query="   ",
                status="success",
                response_time_ms=50.0,
            )
        mock_db.execute_query.assert_not_called()

    def test_record_parameterized_query_security(self, service, mock_db):
        """Corner Case / Security (OWASP A03:2021): Memastikan string interpolation '%' tidak digunakan."""
        dangerous_string = "'; DROP TABLE chatbot_logs; --"
        service.record(
            session_id="sess-003",
            client_ip="127.0.0.1",
            query=dangerous_string,
            status="success",
            response_time_ms=10.0,
        )
        # Verify execute_query is called using parameterized tuples
        args, kwargs = mock_db.execute_query.call_args
        query = args[0]
        params = args[1]
        assert "%s" in query
        assert dangerous_string in params


class TestChatbotLogServiceGetLogs:
    def test_get_logs_queries_db_with_pagination(self, service, mock_db):
        # Mocking return values
        mock_db.execute_query.side_effect = [
            [{"count": 100}],  # First call counts
            [
                {
                    "id": 1,
                    "timestamp": datetime.now(timezone.utc),
                    "session_id": "sess-1",
                    "client_ip": "1.1.1.1",
                    "query": "hai",
                    "status": "success",
                    "response_time_ms": 10.0,
                }
            ]  # Second call gets rows
        ]
        
        result = service.get_logs(page=2, limit=10)
        
        # Verify total and pagination metrics
        assert result.total == 100
        assert result.page == 2
        assert result.limit == 10
        assert len(result.logs) == 1
        
        # Verify 2 queries were executed
        assert mock_db.execute_query.call_count == 2
        
        # Verify LIMIT and OFFSET usage
        offset_call_args = mock_db.execute_query.call_args_list[1][0]
        select_query = offset_call_args[0]
        params = offset_call_args[1]
        
        assert "LIMIT %s OFFSET %s" in select_query.upper() or "LIMIT" in select_query.upper()
        # Offset for page 2 limit 10 is 10
        assert 10 in params

    def test_get_logs_empty_database(self, service, mock_db):
        mock_db.execute_query.side_effect = [
            [{"count": 0}],
            []
        ]
        
        result = service.get_logs(page=1, limit=10)
        assert result.total == 0
        assert len(result.logs) == 0


class TestChatbotLogServiceExport:
    def test_export_csv_valid_range(self, service, mock_db):
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = datetime(2026, 12, 31, tzinfo=timezone.utc)
        
        mock_db.execute_query.return_value = [
             {
                "id": 1,
                "timestamp": datetime(2026, 6, 1, tzinfo=timezone.utc),
                "session_id": "s1",
                "client_ip": "ip",
                "query": "q",
                "status": "success",
                "response_time_ms": 1.0,
            }
        ]
        
        result = service.export(start_date=start, end_date=end, fmt="csv")
        assert result.total_records == 1
        assert "csv" in result.filename
        assert "timestamp" in result.content
        assert "s1" in result.content

    def test_export_json_valid_range(self, service, mock_db):
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = datetime(2026, 12, 31, tzinfo=timezone.utc)
        
        mock_db.execute_query.return_value = [
             {
                "id": 1,
                "timestamp": datetime(2026, 6, 1, tzinfo=timezone.utc),
                "session_id": "s1",
                "client_ip": "ip",
                "query": "q",
                "status": "success",
                "response_time_ms": 1.0,
            }
        ]
        
        result = service.export(start_date=start, end_date=end, fmt="json")
        parsed = json.loads(result.content)
        assert len(parsed) == 1
        assert parsed[0]["session_id"] == "s1"

    def test_export_invalid_format_raises(self, service):
        with pytest.raises(ValueError, match="Format"):
            service.export(
                start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
                end_date=datetime(2026, 12, 31, tzinfo=timezone.utc),
                fmt="xml",
            )
