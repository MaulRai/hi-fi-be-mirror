from datetime import datetime

from core.services.chatbot_toggle_service import ChatbotToggleService


class TestChatbotToggleServiceInit:
    def test_default_state_is_enabled(self):
        service = ChatbotToggleService()
        assert service.is_enabled() is True

    def test_initial_toggled_at_is_set(self):
        service = ChatbotToggleService()
        status = service.get_status()
        assert isinstance(status.toggled_at, datetime)


class TestChatbotToggleServiceToggle:
    def test_toggle_off(self):
        service = ChatbotToggleService()
        result = service.toggle(enabled=False)
        assert result.enabled is False
        assert service.is_enabled() is False

    def test_toggle_on(self):
        service = ChatbotToggleService()
        service.toggle(enabled=False)
        result = service.toggle(enabled=True)
        assert result.enabled is True
        assert service.is_enabled() is True

    def test_toggle_returns_toggle_status_response(self):
        service = ChatbotToggleService()
        result = service.toggle(enabled=False)
        assert hasattr(result, "enabled")
        assert hasattr(result, "toggled_at")

    def test_toggled_at_updates_on_toggle(self):
        service = ChatbotToggleService()
        status_before = service.get_status()
        service.toggle(enabled=False)
        status_after = service.get_status()
        assert status_after.toggled_at >= status_before.toggled_at


class TestChatbotToggleServiceGetStatus:
    def test_get_status_reflects_enabled(self):
        service = ChatbotToggleService()
        status = service.get_status()
        assert status.enabled is True

    def test_get_status_reflects_disabled(self):
        service = ChatbotToggleService()
        service.toggle(enabled=False)
        status = service.get_status()
        assert status.enabled is False

    def test_get_status_toggled_at_is_utc_aware(self):
        service = ChatbotToggleService()
        status = service.get_status()
        assert status.toggled_at.tzinfo is not None


class TestChatbotToggleServiceCornerCases:
    def test_rapid_toggle_multiple_times(self):
        service = ChatbotToggleService()
        for _ in range(10):
            service.toggle(enabled=False)
            service.toggle(enabled=True)
        assert service.is_enabled() is True

    def test_toggle_same_state_twice(self):
        service = ChatbotToggleService()
        service.toggle(enabled=False)
        result = service.toggle(enabled=False)
        assert result.enabled is False

    def test_independent_instances(self):
        """Dua instance service harus memiliki state independen."""
        svc_a = ChatbotToggleService()
        svc_b = ChatbotToggleService()
        svc_a.toggle(enabled=False)
        assert svc_a.is_enabled() is False
        assert svc_b.is_enabled() is True
