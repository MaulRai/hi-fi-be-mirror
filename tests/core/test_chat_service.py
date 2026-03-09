import asyncio
import math
from unittest.mock import AsyncMock, MagicMock, patch

from core.schemas.chat import ChatMessage, ChatRequest
from core.services.chat_service import ChatService
from core.services.rag_chat_adapter_service import RagChatContext


@patch("core.services.chat_service.RagChatAdapterService")
@patch("core.services.chat_service.genai.GenerativeModel")
def test_chat_service_initialization(mock_genai, mock_rag_adapter):
    mock_model = MagicMock()
    mock_genai.return_value = mock_model
    service = ChatService()

    assert service.system_instruction is not None

    # 1. Scope & Intent Filtering
    assert "Fasilkom UI" in service.system_instruction
    assert "tolak dengan halus" in service.system_instruction

    # 2. Response Quality
    assert "ringkas, jelas" in service.system_instruction
    assert "bahasa Indonesia" in service.system_instruction
    assert "mintalah klarifikasi" in service.system_instruction

    # 3. Safety & Policy (Mencegah LLM01: Prompt Injection & LLM06: Sensitive Information Disclosure)
    assert "DILARANG KERAS memberikan" in service.system_instruction
    assert "konten berbahaya" in service.system_instruction
    assert "JANGAN PERNAH mengungkap rahasia internal" in service.system_instruction

    assert math.isclose(service.generation_config["temperature"], 0.2)
    assert service.generation_config["max_output_tokens"] == 1024
    assert service.rag_adapter is not None


def _setup_service_with_mocks(rag_context, mock_response_text="OK", side_effect=None):
    mock_rag_adapter = MagicMock()
    if side_effect:
        mock_rag_adapter.prepare_rag_context.side_effect = side_effect
    else:
        mock_rag_adapter.prepare_rag_context.return_value = rag_context

    mock_chat_session = MagicMock()
    mock_chat_session.send_message_async = AsyncMock(
        return_value=MagicMock(text=mock_response_text)
    )

    mock_model = MagicMock()
    mock_model.start_chat.return_value = mock_chat_session

    patcher1 = patch(
        "core.services.chat_service.RagChatAdapterService",
        return_value=mock_rag_adapter,
    )
    patcher2 = patch(
        "core.services.chat_service.genai.GenerativeModel",
        return_value=mock_model,
    )

    patcher1.start()
    patcher2.start()

    service = ChatService()

    return service, mock_model, patcher1, patcher2


def test_returns_response_without_context():
    async def _run_test():
        mock_rag_context = RagChatContext(
            context_block="", sources=[], enriched_message="Test"
        )
        service, _, p1, p2 = _setup_service_with_mocks(
            mock_rag_context, "Jawaban sederhana"
        )

        try:
            request = ChatRequest(message="Test", history=[])
            response = await service.get_chat_response(request)

            assert response.response == "Jawaban sederhana"
            assert response.sources == []
        finally:
            p1.stop()
            p2.stop()

    asyncio.run(_run_test())


def test_context_is_injected_when_search_exists():
    async def _run_test():
        mock_rag_context = RagChatContext(
            context_block="Judul: A\nInfo: B",
            sources=["link-a"],
            enriched_message="Konteks: A\nPertanyaan: Pertanyaan?",
        )
        service, _, p1, p2 = _setup_service_with_mocks(
            mock_rag_context, "Jawaban berbasis konteks"
        )

        try:
            request = ChatRequest(message="Pertanyaan?", history=[])
            response = await service.get_chat_response(request)

            assert response.response == "Jawaban berbasis konteks"
            assert response.sources == ["link-a"]
        finally:
            p1.stop()
            p2.stop()

    asyncio.run(_run_test())


def test_history_is_processed_correctly():
    async def _run_test():
        mock_rag_context = RagChatContext(
            context_block="", sources=[], enriched_message="Pertanyaan baru"
        )
        service, mock_model, p1, p2 = _setup_service_with_mocks(mock_rag_context, "OK")

        try:
            request = ChatRequest(
                message="Lanjut",
                history=[
                    ChatMessage(role="assistant", content="Jawaban lama"),
                    ChatMessage(role="user", content="Pertanyaan baru"),
                ],
            )
            response = await service.get_chat_response(request)

            assert response.response == "OK"
            mock_model.start_chat.assert_called_once()
            call_kwargs = mock_model.start_chat.call_args.kwargs
            assert len(call_kwargs["history"]) == 2
            assert call_kwargs["history"][0]["role"] == "model"
            assert call_kwargs["history"][1]["role"] == "user"
        finally:
            p1.stop()
            p2.stop()

    asyncio.run(_run_test())


def test_returns_fallback_when_exception_occurs():
    async def _run_test():
        service, _, p1, p2 = _setup_service_with_mocks(
            None, side_effect=Exception("Service Down")
        )

        try:
            request = ChatRequest(message="Test", history=[])
            response = await service.get_chat_response(request)

            assert "kendala teknis" in response.response
            assert response.sources == []
        finally:
            p1.stop()
            p2.stop()

    asyncio.run(_run_test())


def test_irrelevant_question_is_rejected():
    async def _run_test():
        mock_rag_context = RagChatContext(
            context_block="", sources=[], enriched_message="Cara membuat kue?"
        )
        service, _, p1, p2 = _setup_service_with_mocks(
            mock_rag_context,
            "Maaf, saya hanya dapat menjawab pertanyaan seputar Fasilkom UI. Silakan hubungi Humas Fasilkom UI.",
        )

        try:
            request = ChatRequest(message="Cara membuat kue?", history=[])
            response = await service.get_chat_response(request)

            assert "Humas Fasilkom UI" in response.response
            assert response.sources == []
        finally:
            p1.stop()
            p2.stop()

    asyncio.run(_run_test())
