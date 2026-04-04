import logging
from datetime import datetime, timezone

from core.database.postgres_connection import PostgresConnection
from core.schemas.admin import ToggleStatusResponse

logger = logging.getLogger(__name__)


class ChatbotToggleService:
    """Database-backed kill switch untuk chatbot (SCRUM-212)."""

    def __init__(self, db: PostgresConnection) -> None:
        self.db = db
        self._init_db_state_if_empty()

    def _init_db_state_if_empty(self) -> None:
        """Inisialisasi status default (Enabled) jika data di DB masih kosong."""
        try:
            result = self.db.execute_query(
                "SELECT value FROM chatbot_configs WHERE key = 'bot_enabled'"
            )
            if not result:
                self.db.execute_query(
                    "INSERT INTO chatbot_configs (key, value, updated_at) VALUES ('bot_enabled', 'true', %s)",
                    (datetime.now(timezone.utc),),
                )
        except Exception as e:
            logger.error(f"Failed to init chatbot_configs: {e}")

    def is_enabled(self) -> bool:
        """Cek apakah chatbot sedang aktif."""
        try:
            result = self.db.execute_query(
                "SELECT value FROM chatbot_configs WHERE key = 'bot_enabled'"
            )
            if result:
                return result[0]["value"] == "true"
            return True  # Fallback default: Active
        except Exception as e:
            logger.error(f"Error checking is_enabled: {e}")
            return True

    def toggle(self, *, enabled: bool) -> ToggleStatusResponse:
        """Nyalakan atau matikan chatbot dan persist ke DB."""
        val = "true" if enabled else "false"
        now = datetime.now(timezone.utc)
        self.db.execute_query(
            "INSERT INTO chatbot_configs (key, value, updated_at) VALUES ('bot_enabled', %s, %s) "
            "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = EXCLUDED.updated_at",
            (val, now),
        )
        return self.get_status()

    def get_status(self) -> ToggleStatusResponse:
        """Ambil data terbaru beserta waktu perubahannya (toggled_at) dari DB."""
        result = self.db.execute_query(
            "SELECT value, updated_at FROM chatbot_configs WHERE key = 'bot_enabled'"
        )
        if result:
            return ToggleStatusResponse(
                enabled=(result[0]["value"] == "true"),
                toggled_at=result[0]["updated_at"],
            )
        return ToggleStatusResponse(
            enabled=True,
            toggled_at=datetime.now(timezone.utc),
        )
