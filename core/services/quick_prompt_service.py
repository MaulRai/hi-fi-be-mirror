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
        pass  # TODO: Implement DB query

    def update_prompts(self, prompts: List[str]) -> List[str]:
        """Update 3 prompts (bulk override) ke DB."""
        pass  # TODO: Implement Transactional Update
