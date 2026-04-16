import csv
import io
import json
from datetime import datetime, timezone

from core.database.postgres_connection import PostgresConnection
from core.schemas.admin import LogEntry, LogListResponse, LogStatus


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

    def export_generator(
        self,
        start_date: datetime,
        end_date: datetime,
        fmt: str,
    ):
        if start_date > end_date:
            raise ValueError("Tanggal start_date dan end_date tertukar.")

        if fmt not in ["csv", "json"]:
            raise ValueError(
                f"Format '{fmt}' tidak didukung. Gunakan 'csv' atau 'json'."
            )

        sql = """
        SELECT * FROM chatbot_logs
        WHERE timestamp BETWEEN %s AND %s
        ORDER BY timestamp ASC
        """
        rows = self.db.execute_query(sql, (start_date, end_date))

        if fmt == "csv":
            yield "timestamp,session_id,client_ip,query,status,response_time_ms\n"
            for row in rows:
                entry = LogEntry(**row)
                output = io.StringIO()
                writer = csv.writer(output)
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
                yield output.getvalue()
        elif fmt == "json":
            yield "["
            first = True
            for row in rows:
                entry = LogEntry(**row)
                if not first:
                    yield ","
                yield json.dumps(entry.model_dump(mode="json"), ensure_ascii=False)
                first = False
            yield "]"
