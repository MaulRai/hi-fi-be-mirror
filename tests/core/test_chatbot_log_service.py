import csv
import io
import json
from datetime import datetime, timedelta, timezone

import pytest

from core.services.chatbot_log_service import ChatbotLogService


def _make_service_with_logs(count: int = 5) -> ChatbotLogService:
    """Helper: buat service dan isi dengan sejumlah log dummy."""
    service = ChatbotLogService()
    for i in range(count):
        service.record(
            session_id=f"sess-{i:03d}",
            client_ip="127.0.0.1",
            query=f"pertanyaan ke-{i}",
            status="success",
            response_time_ms=50.0 + i,
        )
    return service


class TestChatbotLogServiceRecord:
    def test_record_appends_entry(self):
        service = ChatbotLogService()
        service.record(
            session_id="sess-001",
            client_ip="127.0.0.1",
            query="Apa itu Fasilkom?",
            status="success",
            response_time_ms=120.0,
        )
        result = service.get_logs(page=1, limit=10)
        assert result.total == 1
        assert result.logs[0].query == "Apa itu Fasilkom?"

    def test_record_multiple_entries(self):
        service = _make_service_with_logs(3)
        result = service.get_logs(page=1, limit=10)
        assert result.total == 3

    def test_record_captures_timestamp(self):
        service = ChatbotLogService()
        before = datetime.now(timezone.utc)
        service.record(
            session_id="s1",
            client_ip="10.0.0.1",
            query="test",
            status="success",
            response_time_ms=10.0,
        )
        after = datetime.now(timezone.utc)
        entry = service.get_logs(page=1, limit=1).logs[0]
        assert before <= entry.timestamp <= after

    def test_record_with_error_status(self):
        service = ChatbotLogService()
        service.record(
            session_id="err-1",
            client_ip="127.0.0.1",
            query="gagal",
            status="error",
            response_time_ms=999.0,
        )
        entry = service.get_logs(page=1, limit=1).logs[0]
        assert entry.status == "error"

    def test_record_with_disabled_status(self):
        service = ChatbotLogService()
        service.record(
            session_id="dis-1",
            client_ip="127.0.0.1",
            query="bot mati",
            status="disabled",
            response_time_ms=0.0,
        )
        entry = service.get_logs(page=1, limit=1).logs[0]
        assert entry.status == "disabled"

    def test_record_with_special_characters_in_query(self):
        service = ChatbotLogService()
        special_query = 'Apa "beasiswa" & <prodi> S1?'
        service.record(
            session_id="sp-1",
            client_ip="127.0.0.1",
            query=special_query,
            status="success",
            response_time_ms=30.0,
        )
        entry = service.get_logs(page=1, limit=1).logs[0]
        assert entry.query == special_query


class TestChatbotLogServiceGetLogs:
    def test_get_logs_default_pagination(self):
        service = _make_service_with_logs(5)
        result = service.get_logs()
        assert result.page == 1
        assert result.limit == 10
        assert result.total == 5
        assert len(result.logs) == 5

    def test_get_logs_page_1_limit_2(self):
        service = _make_service_with_logs(5)
        result = service.get_logs(page=1, limit=2)
        assert len(result.logs) == 2
        assert result.total == 5

    def test_get_logs_page_2(self):
        service = _make_service_with_logs(5)
        result = service.get_logs(page=2, limit=2)
        assert len(result.logs) == 2
        assert result.total == 5

    def test_get_logs_last_page_partial(self):
        service = _make_service_with_logs(5)
        result = service.get_logs(page=3, limit=2)
        assert len(result.logs) == 1

    def test_get_logs_page_beyond_total_returns_empty(self):
        service = _make_service_with_logs(3)
        result = service.get_logs(page=99, limit=10)
        assert result.logs == []
        assert result.total == 3

    def test_get_logs_empty_service(self):
        service = ChatbotLogService()
        result = service.get_logs(page=1, limit=10)
        assert result.logs == []
        assert result.total == 0

    def test_get_logs_returns_newest_first(self):
        """Log terbaru harus muncul di atas (descending by timestamp)."""
        from unittest.mock import patch

        service = ChatbotLogService()
        t1 = datetime(2026, 3, 1, 10, 0, 0, tzinfo=timezone.utc)
        t2 = datetime(2026, 3, 1, 11, 0, 0, tzinfo=timezone.utc)

        with patch("core.services.chatbot_log_service.datetime") as mock_dt:
            mock_dt.now.return_value = t1
            mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
            service.record("s1", "127.0.0.1", "pertama", "success", 10.0)

        with patch("core.services.chatbot_log_service.datetime") as mock_dt:
            mock_dt.now.return_value = t2
            mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
            service.record("s2", "127.0.0.1", "kedua", "success", 20.0)

        result = service.get_logs(page=1, limit=10)
        assert result.logs[0].query == "kedua"
        assert result.logs[1].query == "pertama"


class TestChatbotLogServiceExportCsv:
    def test_export_csv_returns_valid_csv(self):
        service = _make_service_with_logs(3)
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = datetime(2026, 12, 31, tzinfo=timezone.utc)
        result = service.export(start_date=start, end_date=end, fmt="csv")
        assert result.total_records == 3
        assert "csv" in result.filename

        reader = csv.reader(io.StringIO(result.content))
        rows = list(reader)
        assert len(rows) == 4  # 1 header + 3 data

    def test_export_csv_has_correct_headers(self):
        service = _make_service_with_logs(1)
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = datetime(2026, 12, 31, tzinfo=timezone.utc)
        result = service.export(start_date=start, end_date=end, fmt="csv")

        reader = csv.reader(io.StringIO(result.content))
        header = next(reader)
        assert "timestamp" in header
        assert "session_id" in header
        assert "query" in header
        assert "status" in header

    def test_export_csv_empty_range(self):
        service = _make_service_with_logs(3)
        start = datetime(2099, 1, 1, tzinfo=timezone.utc)
        end = datetime(2099, 1, 31, tzinfo=timezone.utc)
        result = service.export(start_date=start, end_date=end, fmt="csv")
        assert result.total_records == 0


class TestChatbotLogServiceExportJson:
    def test_export_json_returns_valid_json(self):
        service = _make_service_with_logs(2)
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = datetime(2026, 12, 31, tzinfo=timezone.utc)
        result = service.export(start_date=start, end_date=end, fmt="json")
        assert result.total_records == 2
        assert "json" in result.filename

        parsed = json.loads(result.content)
        assert isinstance(parsed, list)
        assert len(parsed) == 2

    def test_export_json_empty_range(self):
        service = _make_service_with_logs(3)
        start = datetime(2099, 1, 1, tzinfo=timezone.utc)
        end = datetime(2099, 1, 31, tzinfo=timezone.utc)
        result = service.export(start_date=start, end_date=end, fmt="json")
        assert result.total_records == 0
        assert json.loads(result.content) == []


class TestChatbotLogServiceExportFilters:
    def test_export_filters_by_date_range(self):
        service = ChatbotLogService()
        service.record("s1", "127.0.0.1", "lama", "success", 10.0)

        start = datetime.now(timezone.utc) - timedelta(seconds=5)
        end = datetime.now(timezone.utc) + timedelta(seconds=5)
        result = service.export(start_date=start, end_date=end, fmt="json")
        assert result.total_records == 1

    def test_export_boundary_dates_inclusive(self):
        """start_date dan end_date harus inklusif."""
        service = ChatbotLogService()
        service.record("s1", "127.0.0.1", "boundary", "success", 10.0)

        log_time = service.get_logs(page=1, limit=1).logs[0].timestamp
        result = service.export(
            start_date=log_time,
            end_date=log_time + timedelta(seconds=1),
            fmt="json",
        )
        assert result.total_records == 1

    def test_export_invalid_format_raises(self):
        service = ChatbotLogService()
        with pytest.raises(ValueError, match="Format"):
            service.export(
                start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
                end_date=datetime(2026, 12, 31, tzinfo=timezone.utc),
                fmt="xml",
            )

    def test_export_csv_special_characters_escaped(self):
        """Karakter khusus dalam query harus di-escape dengan benar di CSV."""
        service = ChatbotLogService()
        service.record("s1", "127.0.0.1", 'query, "with" commas', "success", 10.0)
        start = datetime.now(timezone.utc) - timedelta(seconds=5)
        end = datetime.now(timezone.utc) + timedelta(seconds=5)
        result = service.export(start_date=start, end_date=end, fmt="csv")

        reader = csv.reader(io.StringIO(result.content))
        rows = list(reader)
        assert len(rows) == 2  # header + 1 data
        data_row = rows[1]
        assert 'query, "with" commas' in data_row
