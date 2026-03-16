from datetime import datetime, timezone

from core.schemas.admin import ToggleStatusResponse


class ChatbotToggleService:
    """In-memory kill switch untuk chatbot.

    Menyediakan mekanisme darurat untuk mematikan
    layanan chatbot secara real-time tanpa restart server.
    """

    def __init__(self) -> None:
        self._enabled: bool = True
        self._toggled_at: datetime = datetime.now(timezone.utc)

    def is_enabled(self) -> bool:
        return self._enabled

    def toggle(self, *, enabled: bool) -> ToggleStatusResponse:
        self._enabled = enabled
        self._toggled_at = datetime.now(timezone.utc)
        return self.get_status()

    def get_status(self) -> ToggleStatusResponse:
        return ToggleStatusResponse(
            enabled=self._enabled,
            toggled_at=self._toggled_at,
        )
