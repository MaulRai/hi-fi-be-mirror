from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from core.schemas.chat import ChatRequest
from core.services.chat_service import ChatService


class TestScrum194Integration:
    """
    Test suite for SCRUM-194: Translation Model Layer integration.
    Positive, Negative, and Corner cases for the full Chat pipeline.
    """

    @pytest.fixture
    def chat_service(self):
        # Patch RagChatAdapterService and get_neo4j_connection to avoid env validation in CI
        with patch(
            "core.services.rag_chat_adapter_service.get_neo4j_connection",
            return_value=MagicMock(),
        ):
            return ChatService()

    @pytest.mark.asyncio
    async def test_full_chat_flow_english_to_indonesian_rag(self, chat_service):
        # Skenario: User tanya "Where is scholarship info?" (English)
        # 1. Detect & Translate -> "Dimana info beasiswa?", "English"
        # 2. RAG retrieval menggunakan "Dimana info beasiswa?"
        # 3. LLM merespons dalam "English"

        request = ChatRequest(message="Where is scholarship info?", history=[])

        # Mock TranslationService
        mock_translation = ("Dimana info beasiswa?", "English")

        # Mock RAG Adapter response
        mock_rag_context = MagicMock()
        mock_rag_context.context_block = "Beasiswa dapat ditemukan di..."
        mock_rag_context.sources = ["https://fasilkom.ui.ac.id/beasiswa"]
        mock_rag_context.enriched_message = "Enriched message with context"

        # Mock Gemini response
        mock_gemini_resp = MagicMock()
        mock_gemini_resp.text = "You can find scholarship info at..."

        with (
            patch(
                "core.services.translation_service.TranslationService.detect_and_translate",
                new_callable=AsyncMock,
            ) as mock_trans,
            patch(
                "core.services.rag_chat_adapter_service.RagChatAdapterService.prepare_rag_context"
            ) as mock_rag,
            patch("google.generativeai.GenerativeModel.start_chat") as mock_chat,
        ):
            mock_trans.return_value = mock_translation
            mock_rag.return_value = mock_rag_context

            mock_session = MagicMock()
            mock_session.send_message_async = AsyncMock(return_value=mock_gemini_resp)
            mock_chat.return_value = mock_session

            response = await chat_service.get_chat_response(request)

            # Assertions
            mock_trans.assert_called_once_with("Where is scholarship info?")
            # RAG should be called with TRANSLATED query
            mock_rag.assert_called_once()
            _, kwargs = mock_rag.call_args
            assert kwargs["user_message"] == "Dimana info beasiswa?"
            assert kwargs["original_message"] == "Where is scholarship info?"
            assert kwargs["language"] == "English"

            assert "You can find" in response.response
            assert response.sources == ["https://fasilkom.ui.ac.id/beasiswa"]

    @pytest.mark.asyncio
    async def test_chat_flow_fallback_on_translation_error(self, chat_service):
        # Skenario: Translation melempar error, harus fallback ke kueri asli
        request = ChatRequest(message="English query", history=[])

        with (
            patch(
                "core.services.translation_service.TranslationService.detect_and_translate",
                side_effect=Exception("API Error"),
            ),
            patch(
                "core.services.rag_chat_adapter_service.RagChatAdapterService.prepare_rag_context"
            ) as mock_rag,
            patch("google.generativeai.GenerativeModel.start_chat") as mock_chat,
        ):
            mock_rag.return_value = MagicMock(
                context_block="...", sources=[], enriched_message="..."
            )
            mock_session = MagicMock()
            mock_session.send_message_async = AsyncMock(
                return_value=MagicMock(text="Original answer")
            )
            mock_chat.return_value = mock_session

            await chat_service.get_chat_response(request)

            # Harus fallback ke original message
            mock_rag.assert_called_once()
            _, kwargs = mock_rag.call_args
            assert kwargs["user_message"] == "English query"
            assert kwargs["language"] == "Indonesian"
