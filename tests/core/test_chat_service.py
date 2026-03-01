import pytest
from unittest.mock import patch, MagicMock

from core.services.chat_service import ChatService


def test_chat_service_initialization():
    mock_model = MagicMock()

    with patch("core.services.chat_service.genai.GenerativeModel", return_value=mock_model):

        service = ChatService()

        assert service.system_instruction is not None
        assert service.generation_config["temperature"] == 0.2
        assert service.generation_config["max_output_tokens"] == 1024