import pytest
from datetime import datetime, timezone
from unittest.mock import MagicMock

from core.services.chatbot_toggle_service import ChatbotToggleService
from core.database.postgres_connection import PostgresConnection


@pytest.fixture
def mock_db():
    db = MagicMock(spec=PostgresConnection)
    # Default to empty db
    db.execute_query.return_value = []
    return db


class TestChatbotToggleServiceInit:
    def test_init_default_status_enabled_empty_db(self, mock_db):
        """[E] Status default bot adalah 'Active' saat pertama kali dijalankan tanpa entry."""
        service = ChatbotToggleService(mock_db)
        
        # Check if INSERT was called to initialize empty DB
        assert mock_db.execute_query.call_count == 2 # 1 for SELECT, 1 for INSERT
        insert_call_args = mock_db.execute_query.call_args_list[1][0]
        assert "INSERT INTO chatbot_configs" in insert_call_args[0]
        assert "'bot_enabled', 'true'" in insert_call_args[0] # Value inserted defaults to 'true' in SQL string
        assert isinstance(insert_call_args[1][0], datetime) # Parameter 1 is datetime

        status = service.get_status()
        assert status.enabled is True

    def test_init_db_error_handled_gracefully(self, mock_db):
        mock_db.execute_query.side_effect = RuntimeError("DB Connection Timeout")
        service = ChatbotToggleService(mock_db)
        # Should not crash, fallback active
        assert service.is_enabled() is True

class TestChatbotToggleServiceToggle:
    def test_toggle_off(self, mock_db):
        service = ChatbotToggleService(mock_db)
        
        # Setup mock to simulate DB returns 'false' after toggle
        now = datetime.now(timezone.utc)
        mock_db.execute_query.return_value = [{"value": "false", "updated_at": now}]
        
        result = service.toggle(enabled=False)
        assert result.enabled is False
        assert result.toggled_at == now

        # Verify SQL used ON CONFLICT
        toggle_call_args = mock_db.execute_query.call_args_list[-2][0] 
        assert "ON CONFLICT" in toggle_call_args[0]
        assert toggle_call_args[1][0] == "false" # First param value is 'false'

    def test_toggle_on(self, mock_db):
        service = ChatbotToggleService(mock_db)
        
        now = datetime.now(timezone.utc)
        mock_db.execute_query.return_value = [{"value": "true", "updated_at": now}]
        
        result = service.toggle(enabled=True)
        assert result.enabled is True

    def test_toggle_exception(self, mock_db):
        service = ChatbotToggleService(mock_db)
        
        # Simulate DB timeout / locked during toggle
        mock_db.execute_query.side_effect = RuntimeError("DB Locked")
        with pytest.raises(RuntimeError):
            service.toggle(enabled=False)


class TestChatbotToggleServiceGetStatus:
    def test_get_status_from_db(self, mock_db):
        service = ChatbotToggleService(mock_db)
        
        past_time = datetime(2025, 1, 1, tzinfo=timezone.utc)
        mock_db.execute_query.return_value = [{"value": "false", "updated_at": past_time}]
        
        status = service.get_status()
        assert status.enabled is False
        assert status.toggled_at == past_time

    def test_is_enabled_from_db(self, mock_db):
        service = ChatbotToggleService(mock_db)
        mock_db.execute_query.return_value = [{"value": "false", "updated_at": datetime.now()}]
        
        assert service.is_enabled() is False

    def test_is_enabled_empty_db(self, mock_db):
        service = ChatbotToggleService(mock_db)
        mock_db.execute_query.return_value = []
        
        # If DB query works but returns no records, fallback to True
        assert service.is_enabled() is True

    def test_is_enabled_exception_fallback(self, mock_db):
        service = ChatbotToggleService(mock_db)
        mock_db.execute_query.side_effect = RuntimeError("Timeout")
        
        # fallbacks to True
        assert service.is_enabled() is True
