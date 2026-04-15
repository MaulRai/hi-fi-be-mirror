from unittest.mock import AsyncMock, MagicMock, patch

import google.api_core.exceptions
import pytest

from core.schemas.chat import ChatRequest
from core.services.chat_service import ChatService


@pytest.mark.asyncio
async def test_chat_service_retries_on_resource_exhausted():
    # Setup mock RAG context so it doesnt fail early
    mock_rag_context = MagicMock()
    mock_rag_context.context_block = "Some context"
    mock_rag_context.enriched_message = "Enriched"
    mock_rag_context.sources = []

    mock_rag_adapter = MagicMock()
    mock_rag_adapter.prepare_rag_context.return_value = mock_rag_context

    mock_chat_session = MagicMock()

    # Configure send_message_async to throw ResourceExhausted once, then succeed
    mock_chat_session.send_message_async = AsyncMock()
    mock_chat_session.send_message_async.side_effect = [
        google.api_core.exceptions.ResourceExhausted("Rate Limit Hit"),
        MagicMock(text="Success Response After Retry"),
    ]

    mock_model = MagicMock()
    mock_model.start_chat.return_value = mock_chat_session

    with (
        patch(
            "core.services.chat_service.genai.GenerativeModel", return_value=mock_model
        ),
        patch(
            "core.services.chat_service.RagChatAdapterService",
            return_value=mock_rag_adapter,
        ),
    ):
        service = ChatService()

        # Mock api_key_manager behavior so it knows it has multiple keys for retry
        service.api_key_manager = MagicMock()
        service.api_key_manager.keys = ["key1", "key2"]
        service.api_key_manager.get_active_key = AsyncMock(return_value="key2")
        service.api_key_manager.mark_exhausted = AsyncMock()

        request = ChatRequest(message="Hello", history=[])
        response = await service.get_chat_response(request)

        assert response.response == "Success Response After Retry"
        assert mock_chat_session.send_message_async.call_count == 2
        service.api_key_manager.mark_exhausted.assert_called_once()


@pytest.mark.asyncio
async def test_chat_service_fails_when_all_retries_exhausted():
    # Setup mock RAG context
    mock_rag_context = MagicMock()
    mock_rag_context.context_block = "Some context"
    mock_rag_context.enriched_message = "Enriched"
    mock_rag_context.sources = []
    mock_rag_adapter = MagicMock()
    mock_rag_adapter.prepare_rag_context.return_value = mock_rag_context

    mock_chat_session = MagicMock()

    # Configure send_message_async to constantly throw ResourceExhausted
    mock_chat_session.send_message_async = AsyncMock()
    mock_chat_session.send_message_async.side_effect = (
        google.api_core.exceptions.ResourceExhausted("Rate Limit Hit")
    )

    mock_model = MagicMock()
    mock_model.start_chat.return_value = mock_chat_session

    with (
        patch(
            "core.services.chat_service.genai.GenerativeModel", return_value=mock_model
        ),
        patch(
            "core.services.chat_service.RagChatAdapterService",
            return_value=mock_rag_adapter,
        ),
    ):
        service = ChatService()
        service.api_key_manager = MagicMock()
        service.api_key_manager.keys = ["key1", "key2"]
        service.api_key_manager.get_active_key = AsyncMock(return_value="key2")
        service.api_key_manager.mark_exhausted = AsyncMock()

        request = ChatRequest(message="Hello", history=[])
        response = await service.get_chat_response(request)

        assert "mengalami kendala teknis" in response.response
        assert mock_chat_session.send_message_async.call_count == 2
        assert service.api_key_manager.mark_exhausted.call_count == 1


@pytest.mark.asyncio
async def test_chat_service_translation_exception_fallback():
    # Throw an exception during detect_and_translate to trigger fallback
    mock_rag_context = MagicMock()
    mock_rag_context.context_block = "Some context"
    mock_rag_context.enriched_message = "Enriched"
    mock_rag_context.sources = []
    mock_rag_adapter = MagicMock()
    mock_rag_adapter.prepare_rag_context.return_value = mock_rag_context

    # We patch TranslationService directly
    with (
        patch("core.services.chat_service.genai.GenerativeModel"),
        patch(
            "core.services.chat_service.RagChatAdapterService",
            return_value=mock_rag_adapter,
        ),
        patch(
            "core.services.chat_service.TranslationService"
        ) as mock_translation_service_class,
    ):
        mock_translation_service = MagicMock()
        mock_translation_service.detect_and_translate = AsyncMock(
            side_effect=Exception("Translation Error")
        )
        mock_translation_service_class.return_value = mock_translation_service

        service = ChatService()

        # Override send_message_async so it succeeds immediately
        mock_chat_session = MagicMock()
        mock_chat_session.send_message_async = AsyncMock(
            return_value=MagicMock(text="Hello response")
        )
        service.model.start_chat.return_value = mock_chat_session

        request = ChatRequest(message="Original Message", history=[])
        response = await service.get_chat_response(request)

        assert response.response == "Hello response"
        mock_rag_adapter.prepare_rag_context.assert_called_once_with(
            user_message="Original Message",
            top_k=15,
            original_message="Original Message",
            language="Indonesian",
        )
