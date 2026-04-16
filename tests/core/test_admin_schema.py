from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from core.schemas.admin import (
    LogEntry,
    LogExportRequest,
    LogExportResponse,
    LogListResponse,
    ToggleRequest,
    ToggleStatusResponse,
)


class TestToggleRequest:
    def test_valid_enable(self):
        req = ToggleRequest(enabled=True)
        assert req.enabled is True

    def test_valid_disable(self):
        req = ToggleRequest(enabled=False)
        assert req.enabled is False

    def test_invalid_not_bool(self):
        with pytest.raises(ValidationError):
            ToggleRequest(enabled="bukan_boolean")

    def test_missing_enabled_field(self):
        with pytest.raises(ValidationError):
            ToggleRequest()


class TestToggleStatusResponse:
    def test_valid_response(self):
        now = datetime.now(timezone.utc)
        resp = ToggleStatusResponse(enabled=True, toggled_at=now)
        assert resp.enabled is True
        assert resp.toggled_at == now

    def test_toggled_at_must_be_datetime(self):
        with pytest.raises(ValidationError):
            ToggleStatusResponse(enabled=True, toggled_at="bukan-datetime")

    def test_enabled_must_be_bool(self):
        with pytest.raises(ValidationError):
            ToggleStatusResponse(enabled=[1, 2], toggled_at=datetime.now(timezone.utc))


class TestLogEntry:
    def test_valid_log_entry(self):
        entry = LogEntry(
            timestamp=datetime.now(timezone.utc),
            session_id="sess-001",
            client_ip="127.0.0.1",
            query="Apa itu Fasilkom?",
            status="success",
            response_time_ms=120.5,
        )
        assert entry.session_id == "sess-001"
        assert entry.status == "success"
        assert entry.response_time_ms == pytest.approx(120.5)

    def test_valid_log_entry_error_status(self):
        entry = LogEntry(
            timestamp=datetime.now(timezone.utc),
            session_id="sess-002",
            client_ip="192.168.1.1",
            query="beasiswa",
            status="error",
            response_time_ms=5000.0,
        )
        assert entry.status == "error"

    def test_valid_log_entry_disabled_status(self):
        entry = LogEntry(
            timestamp=datetime.now(timezone.utc),
            session_id="sess-003",
            client_ip="10.0.0.1",
            query="halo",
            status="disabled",
            response_time_ms=0.0,
        )
        assert entry.status == "disabled"

    def test_status_can_be_arbitrary_string(self):
        entry = LogEntry(
            timestamp=datetime.now(timezone.utc),
            session_id="sess-err",
            client_ip="127.0.0.1",
            query="test",
            status="error: Quota Exceeded API",
            response_time_ms=100.0,
        )
        assert entry.status == "error: Quota Exceeded API"

    def test_negative_response_time_rejected(self):
        with pytest.raises(ValidationError):
            LogEntry(
                timestamp=datetime.now(timezone.utc),
                session_id="sess-neg",
                client_ip="127.0.0.1",
                query="test",
                status="success",
                response_time_ms=-10.0,
            )

    def test_empty_query_rejected(self):
        with pytest.raises(ValidationError):
            LogEntry(
                timestamp=datetime.now(timezone.utc),
                session_id="sess-empty",
                client_ip="127.0.0.1",
                query="",
                status="success",
                response_time_ms=50.0,
            )


class TestLogExportRequest:
    def test_valid_csv_export(self):
        req = LogExportRequest(
            start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2026, 1, 31, tzinfo=timezone.utc),
            format="csv",
        )
        assert req.format == "csv"

    def test_valid_json_export(self):
        req = LogExportRequest(
            start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2026, 1, 31, tzinfo=timezone.utc),
            format="json",
        )
        assert req.format == "json"

    def test_invalid_format_rejected(self):
        with pytest.raises(ValidationError):
            LogExportRequest(
                start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
                end_date=datetime(2026, 1, 31, tzinfo=timezone.utc),
                format="xml",
            )

    def test_end_before_start_rejected(self):
        with pytest.raises(ValidationError):
            LogExportRequest(
                start_date=datetime(2026, 3, 15, tzinfo=timezone.utc),
                end_date=datetime(2026, 3, 1, tzinfo=timezone.utc),
                format="csv",
            )

    def test_same_start_and_end_date_accepted(self):
        same_day = datetime(2026, 3, 10, tzinfo=timezone.utc)
        req = LogExportRequest(
            start_date=same_day,
            end_date=same_day,
            format="csv",
        )
        assert req.start_date == req.end_date

    def test_max_range_exceeded_rejected(self):
        """Export range > 90 hari harus ditolak untuk mencegah resource exhaustion (A04)."""
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = start + timedelta(days=91)
        with pytest.raises(ValidationError):
            LogExportRequest(
                start_date=start,
                end_date=end,
                format="csv",
            )

    def test_exactly_90_days_accepted(self):
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = start + timedelta(days=90)
        req = LogExportRequest(
            start_date=start,
            end_date=end,
            format="json",
        )
        assert (req.end_date - req.start_date).days == 90

    def test_missing_start_date_rejected(self):
        with pytest.raises(ValidationError):
            LogExportRequest(
                end_date=datetime(2026, 3, 1, tzinfo=timezone.utc),
                format="csv",
            )

    def test_missing_end_date_rejected(self):
        with pytest.raises(ValidationError):
            LogExportRequest(
                start_date=datetime(2026, 3, 1, tzinfo=timezone.utc),
                format="csv",
            )


class TestLogExportResponse:
    def test_valid_export_response(self):
        resp = LogExportResponse(
            filename="chatbot_logs_2026-03.csv",
            content="timestamp,query\n2026-03-01,halo",
            total_records=1,
        )
        assert resp.total_records == 1
        assert "csv" in resp.filename

    def test_zero_records_accepted(self):
        resp = LogExportResponse(
            filename="empty.json",
            content="[]",
            total_records=0,
        )
        assert resp.total_records == 0

    def test_negative_total_rejected(self):
        with pytest.raises(ValidationError):
            LogExportResponse(
                filename="bad.csv",
                content="data",
                total_records=-1,
            )


class TestLogListResponse:
    def test_valid_list_response(self):
        entry = LogEntry(
            timestamp=datetime.now(timezone.utc),
            session_id="s1",
            client_ip="127.0.0.1",
            query="test",
            status="success",
            response_time_ms=50.0,
        )
        resp = LogListResponse(logs=[entry], total=1, page=1, limit=10)
        assert resp.total == 1
        assert len(resp.logs) == 1

    def test_empty_logs_accepted(self):
        resp = LogListResponse(logs=[], total=0, page=1, limit=10)
        assert resp.total == 0
        assert resp.logs == []

    def test_page_must_be_positive(self):
        with pytest.raises(ValidationError):
            LogListResponse(logs=[], total=0, page=0, limit=10)

    def test_limit_must_be_positive(self):
        with pytest.raises(ValidationError):
            LogListResponse(logs=[], total=0, page=1, limit=0)

    def test_limit_max_100(self):
        with pytest.raises(ValidationError):
            LogListResponse(logs=[], total=0, page=1, limit=101)

    def test_negative_total_rejected(self):
        with pytest.raises(ValidationError):
            LogListResponse(logs=[], total=-1, page=1, limit=10)
