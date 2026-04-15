import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from core.schemas.chat import ChatRequest
from core.services.chat_service import ChatService
from core.services.rag_chat_adapter_service import RagChatContext


def test_try_block_unexpected_exception_triggers_fallback():
    async def _run_test():
        # Prepare a valid non-empty RAG context so code proceeds into model call
        mock_rag_context = RagChatContext(
            context_block="Some context",
            sources=[],
            enriched_message="Enriched",
        )

        mock_rag_adapter = MagicMock()
        mock_rag_adapter.prepare_rag_context.return_value = mock_rag_context

        # Model/chat session that raises a generic exception on send
        mock_chat_session = MagicMock()
        mock_chat_session.send_message_async = AsyncMock(side_effect=Exception("boom"))

        mock_model = MagicMock()
        mock_model.start_chat.return_value = mock_chat_session

        mock_log_service = MagicMock()

        with (
            patch(
                "core.services.chat_service.RagChatAdapterService",
                return_value=mock_rag_adapter,
            ),
            patch(
                "core.services.chat_service.genai.GenerativeModel",
                return_value=mock_model,
            ),
        ):
            service = ChatService(log_service=mock_log_service)

            request = ChatRequest(message="Hello", history=[])
            response = await service.get_chat_response(request)

            # Outer fallback response
            assert "kendala teknis" in response.response
            # Ensure error was logged via log_service
            mock_log_service.record.assert_called_once()

    asyncio.run(_run_test())
