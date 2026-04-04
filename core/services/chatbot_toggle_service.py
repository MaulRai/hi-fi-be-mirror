import logging
from datetime import datetime, timezone

from core.database.postgres_connection import PostgresConnection
from core.schemas.admin import ToggleStatusResponse

logger = logging.getLogger(__name__)


class ChatbotToggleService:
    """Database-backed kill switch untuk chatbot (SCRUM-212)."""

    def __init__(self, db: PostgresConnection) -> None:
        self.db = db

    def is_enabled(self) -> bool:
        """Cek apakah chatbot sedang aktif."""
        pass 

    def toggle(self, *, enabled: bool) -> ToggleStatusResponse:
        """Nyalakan atau matikan chatbot dan persist ke DB."""
        pass 

    def get_status(self) -> ToggleStatusResponse:
        """Ambil data terbaru beserta waktu perubahannya (toggled_at) dari DB."""
        pass 
