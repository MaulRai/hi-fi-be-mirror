import logging
from typing import List

from core.database.postgres_connection import PostgresConnection

logger = logging.getLogger(__name__)


class QuickPromptService:
    """Service to manage UI Quick Prompts (SCRUM-219)."""

    DEFAULT_PROMPTS = [
        "Apa saja jurusan di Fasilkom?",
        "Bagaimana cara daftar PPKB?",
        "Siapa itu Wisnu Jatmiko?",
    ]

    def __init__(self, db: PostgresConnection) -> None:
        self.db = db

    def get_prompts(self) -> List[str]:
        """Ambil 3 prompts dari DB. Jika kosong, return DEFAULT_PROMPTS."""
        try:
            result = self.db.execute_query(
                "SELECT text FROM quick_prompts ORDER BY position ASC LIMIT 3"
            )
            if not result:
                return self.DEFAULT_PROMPTS
            return [row["text"] for row in result]
        except Exception as e:
            logger.error(f"Error getting quick prompts: {e}")
            return self.DEFAULT_PROMPTS

    def update_prompts(self, prompts: List[str]) -> List[str]:
        """Update 3 prompts (bulk override) ke DB."""
        # Secara teknis kita delete dulu semua lama, lalu insert yang baru
        try:
            self.db.execute_query("DELETE FROM quick_prompts")
            for i, text in enumerate(prompts):
                self.db.execute_query(
                    "INSERT INTO quick_prompts (text, position) VALUES (%s, %s)",
                    (text, i),
                )
            return prompts
        except Exception as e:
            logger.error(f"Error updating quick prompts: {e}")
            raise e
