import csv
import io
import json
from datetime import datetime, timezone

from core.schemas.admin import LogEntry, LogExportResponse, LogListResponse, LogStatus


class ChatbotLogService:
    """In-memory logging service untuk mencatat setiap interaksi chatbot."""

    def __init__(self) -> None:
        self._logs: list[LogEntry] = []

    def record(
        self,
        session_id: str,
        client_ip: str,
        query: str,
        status: LogStatus,
        response_time_ms: float,
    ) -> None:
        entry = LogEntry(
            timestamp=datetime.now(timezone.utc),
            session_id=session_id,
            client_ip=client_ip,
            query=query,
            status=status,
            response_time_ms=response_time_ms,
        )
        self._logs.append(entry)

    def get_logs(self, page: int = 1, limit: int = 10) -> LogListResponse:
        sorted_logs = sorted(self._logs, key=lambda e: e.timestamp, reverse=True)
        start = (page - 1) * limit
        end = start + limit
        page_logs = sorted_logs[start:end]
        return LogListResponse(
            logs=page_logs,
            total=len(self._logs),
            page=page,
            limit=limit,
        )

    def export(
        self,
        start_date: datetime,
        end_date: datetime,
        fmt: str,
    ) -> LogExportResponse:
        filtered = [
            entry for entry in self._logs if start_date <= entry.timestamp <= end_date
        ]

        if fmt == "csv":
            content = self._to_csv(filtered)
            filename = f"chatbot_logs_{start_date:%Y%m%d}_{end_date:%Y%m%d}.csv"
        elif fmt == "json":
            content = self._to_json(filtered)
            filename = f"chatbot_logs_{start_date:%Y%m%d}_{end_date:%Y%m%d}.json"
        else:
            raise ValueError(
                f"Format '{fmt}' tidak didukung. Gunakan 'csv' atau 'json'."
            )

        return LogExportResponse(
            filename=filename,
            content=content,
            total_records=len(filtered),
        )

    @staticmethod
    def _to_csv(entries: list[LogEntry]) -> str:
        output = io.StringIO()
        fields = [
            "timestamp",
            "session_id",
            "client_ip",
            "query",
            "status",
            "response_time_ms",
        ]
        writer = csv.writer(output)
        writer.writerow(fields)
        for entry in entries:
            writer.writerow(
                [
                    entry.timestamp.isoformat(),
                    entry.session_id,
                    entry.client_ip,
                    entry.query,
                    entry.status,
                    entry.response_time_ms,
                ]
            )
        return output.getvalue()

    @staticmethod
    def _to_json(entries: list[LogEntry]) -> str:
        return json.dumps(
            [entry.model_dump(mode="json") for entry in entries],
            ensure_ascii=False,
            indent=2,
        )
