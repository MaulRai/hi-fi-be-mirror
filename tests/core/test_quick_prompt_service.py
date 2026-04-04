from unittest.mock import MagicMock

import pytest

from core.database.postgres_connection import PostgresConnection
from core.services.quick_prompt_service import QuickPromptService


@pytest.fixture
def mock_db() -> MagicMock:
    return MagicMock(spec=PostgresConnection)


class TestQuickPromptServiceGet:
    def test_get_prompts_empty_db_returns_default(self, mock_db: MagicMock):
        """[E] Return fallback jika DB kosong."""
        service = QuickPromptService(mock_db)
        mock_db.execute_query.return_value = []
        
        prompts = service.get_prompts()
        
        assert len(prompts) == 3
        assert prompts == QuickPromptService.DEFAULT_PROMPTS

    def test_get_prompts_from_db_returns_ordered(self, mock_db: MagicMock):
        """[+] Return prompts dari DB terurut berdasarkan position."""
        service = QuickPromptService(mock_db)
        mock_db.execute_query.return_value = [
            {"text": "Isi A", "position": 0},
            {"text": "Isi B", "position": 1},
            {"text": "Isi C", "position": 2},
        ]
        
        prompts = service.get_prompts()
        
        assert prompts == ["Isi A", "Isi B", "Isi C"]
        # Verify query order
        query = mock_db.execute_query.call_args[0][0]
        assert "ORDER BY position" in query

    def test_get_prompts_exception_fallback(self, mock_db: MagicMock):
        """[-] Fallback ke default jika DB error."""
        service = QuickPromptService(mock_db)
        mock_db.execute_query.side_effect = Exception("DB Down")
        
        prompts = service.get_prompts()
        assert prompts == QuickPromptService.DEFAULT_PROMPTS


class TestQuickPromptServiceUpdate:
    def test_update_prompts_success(self, mock_db: MagicMock):
        """[+] Update 3 prompts berhasil (menghapus yang lama dan insert baru)."""
        service = QuickPromptService(mock_db)
        new_prompts = ["New 1", "New 2", "New 3"]
        
        result = service.update_prompts(new_prompts)
        
        assert result == new_prompts
        # Verify transactional nature (DELETE then INSERTs)
        # We expect 1 delete and 3 inserts
        assert mock_db.execute_query.call_count >= 2
        delete_call = mock_db.execute_query.call_args_list[0][0][0]
        insert_call = mock_db.execute_query.call_args_list[1][0][0]
        assert "DELETE FROM quick_prompts" in delete_call
        assert "INSERT INTO quick_prompts" in insert_call

    def test_update_prompts_db_error(self, mock_db: MagicMock):
        """[-] Berhenti jika DB error saat delete/insert."""
        service = QuickPromptService(mock_db)
        mock_db.execute_query.side_effect = Exception("Write failed")
        
        with pytest.raises(Exception):
            service.update_prompts(["1", "2", "3"])
