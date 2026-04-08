import csv
import io
import json
from datetime import datetime, timezone

from core.database.postgres_connection import PostgresConnection
from core.schemas.admin import LogEntry, LogExportResponse, LogListResponse, LogStatus


class ChatbotLogService:
    """Database-backed logging service untuk mencatat setiap interaksi chatbot (SCRUM-216)."""

    def __init__(self, db: PostgresConnection) -> None:
        self.db = db

    def record(
        self,
        session_id: str,
        client_ip: str,
        query: str,
        status: LogStatus,
        response_time_ms: float,
    ) -> None:
        if not query.strip() or not session_id.strip():
            raise ValueError("Query atau Session ID tidak boleh kosong")

        sql = """
        INSERT INTO chatbot_logs
        (timestamp, session_id, client_ip, query, status, response_time_ms)
        VALUES (%s, %s, %s, %s, %s, %s)
        """
        params = (
            datetime.now(timezone.utc),
            session_id,
            client_ip,
            query[:5000],  # OWASP prevention: membatasi panjang input
            status,
            response_time_ms,
        )
        self.db.execute_query(sql, params)

    def get_logs(self, page: int = 1, limit: int = 10) -> LogListResponse:
        count_sql = "SELECT COUNT(*) as count FROM chatbot_logs"
        count_res = self.db.execute_query(count_sql)
        total = count_res[0]["count"] if count_res else 0

        offset = (page - 1) * limit
        sql = """
        SELECT * FROM chatbot_logs
        ORDER BY timestamp DESC
        LIMIT %s OFFSET %s
        """
        rows = self.db.execute_query(sql, (limit, offset))

        logs = [LogEntry(**row) for row in rows]

        return LogListResponse(
            logs=logs,
            total=total,
            page=page,
            limit=limit,
        )

    def export(
        self,
        start_date: datetime,
        end_date: datetime,
        fmt: str,
    ) -> LogExportResponse:
        if fmt not in ["csv", "json"]:
            raise ValueError(
                f"Format '{fmt}' tidak didukung. Gunakan 'csv' atau 'json'."
            )

        # Mengambil semua data terlebih dahulu,
        # pengolahan BETWEEN SQL dan generator akan di-handle di subtask berikutnya (SCRUM-222).
        sql = "SELECT * FROM chatbot_logs ORDER BY timestamp ASC"
        rows = self.db.execute_query(sql)
        all_logs = [LogEntry(**row) for row in rows]

        # In-memory filter (seperti implementasi lama)
        logs = [
            entry for entry in all_logs if start_date <= entry.timestamp <= end_date
        ]

        if fmt == "csv":
            content = self._to_csv(logs)
            filename = f"chatbot_logs_{start_date:%Y%m%d}_{end_date:%Y%m%d}.csv"
        else:
            content = self._to_json(logs)
            filename = f"chatbot_logs_{start_date:%Y%m%d}_{end_date:%Y%m%d}.json"

        return LogExportResponse(
            filename=filename,
            content=content,
            total_records=len(logs),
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
