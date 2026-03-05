import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from core.schemas.chat import ChatMessage, ChatRequest
from core.services.chat_service import ChatService


def test_chat_service_initialization():
    mock_model = MagicMock()

    with patch(
        "core.services.chat_service.genai.GenerativeModel", return_value=mock_model
    ):
        service = ChatService()

        assert service.system_instruction is not None
        assert service.generation_config["temperature"] == 0.2
        assert service.generation_config["max_output_tokens"] == 1024


def test_returns_response_without_context():
    async def _run_test():
        # search kosong
        mock_search_result = MagicMock()
        mock_search_result.results = []

        mock_search_service = MagicMock()
        mock_search_service.advanced_search.return_value = mock_search_result

        # gemini sukses
        mock_chat_session = MagicMock()
        mock_chat_session.send_message_async = AsyncMock(
            return_value=MagicMock(text="Jawaban sederhana")
        )

        mock_model = MagicMock()
        mock_model.start_chat.return_value = mock_chat_session

        with (
            patch(
                "core.services.chat_service.get_search_service",
                return_value=mock_search_service,
            ),
            patch(
                "core.services.chat_service.genai.GenerativeModel",
                return_value=mock_model,
            ),
        ):
            service = ChatService()

            request = ChatRequest(message="Test", history=[])

            response = await service.get_chat_response(request)

            assert response.response == "Jawaban sederhana"
            assert response.sources == []

    asyncio.run(_run_test())


def test_context_is_injected_when_search_exists():
    async def _run_test():
        mock_item = MagicMock()
        mock_item.title = "Judul A"
        mock_item.snippet = "Snippet A"
        mock_item.tautan = "link-a"

        mock_search_result = MagicMock()
        mock_search_result.results = [mock_item]

        mock_search_service = MagicMock()
        mock_search_service.advanced_search.return_value = mock_search_result

        mock_chat_session = MagicMock()
        mock_chat_session.send_message_async = AsyncMock(
            return_value=MagicMock(text="Jawaban berbasis konteks")
        )

        mock_model = MagicMock()
        mock_model.start_chat.return_value = mock_chat_session

        with (
            patch(
                "core.services.chat_service.get_search_service",
                return_value=mock_search_service,
            ),
            patch(
                "core.services.chat_service.genai.GenerativeModel",
                return_value=mock_model,
            ),
        ):
            service = ChatService()

            request = ChatRequest(message="Pertanyaan?", history=[])

            response = await service.get_chat_response(request)

            assert response.response == "Jawaban berbasis konteks"
            assert response.sources == ["link-a"]

    asyncio.run(_run_test())


def test_history_is_processed_correctly():
    async def _run_test():
        mock_search_result = MagicMock()
        mock_search_result.results = []

        mock_search_service = MagicMock()
        mock_search_service.advanced_search.return_value = mock_search_result

        mock_chat_session = MagicMock()
        mock_chat_session.send_message_async = AsyncMock(
            return_value=MagicMock(text="OK")
        )

        mock_model = MagicMock()
        mock_model.start_chat.return_value = mock_chat_session

        with (
            patch(
                "core.services.chat_service.get_search_service",
                return_value=mock_search_service,
            ),
            patch(
                "core.services.chat_service.genai.GenerativeModel",
                return_value=mock_model,
            ),
        ):
            service = ChatService()

            request = ChatRequest(
                message="Lanjut",
                history=[
                    ChatMessage(role="assistant", content="Jawaban lama"),
                    ChatMessage(role="user", content="Pertanyaan baru"),
                ],
            )

            response = await service.get_chat_response(request)

            assert response.response == "OK"

    asyncio.run(_run_test())


def test_duplicate_sources_are_removed():
    async def _run_test():
        item1 = MagicMock(title="A", snippet="Info A", tautan="same-link")
        item2 = MagicMock(title="B", snippet="Info B", tautan="same-link")

        mock_search_result = MagicMock()
        mock_search_result.results = [item1, item2]

        mock_search_service = MagicMock()
        mock_search_service.advanced_search.return_value = mock_search_result

        mock_chat_session = MagicMock()
        mock_chat_session.send_message_async = AsyncMock(
            return_value=MagicMock(text="OK")
        )

        mock_model = MagicMock()
        mock_model.start_chat.return_value = mock_chat_session

        with (
            patch(
                "core.services.chat_service.get_search_service",
                return_value=mock_search_service,
            ),
            patch(
                "core.services.chat_service.genai.GenerativeModel",
                return_value=mock_model,
            ),
        ):
            service = ChatService()
            request = ChatRequest(message="Test", history=[])

            response = await service.get_chat_response(request)

            assert len(response.sources) == 1

    asyncio.run(_run_test())


def test_returns_fallback_when_exception_occurs():
    async def _run_test():
        mock_search_service = MagicMock()
        mock_search_service.advanced_search.side_effect = Exception("DB Down")

        with patch(
            "core.services.chat_service.get_search_service",
            return_value=mock_search_service,
        ):
            service = ChatService()

            request = ChatRequest(message="Test", history=[])

            response = await service.get_chat_response(request)

            assert "kendala teknis" in response.response
            assert response.sources == []

    asyncio.run(_run_test())
