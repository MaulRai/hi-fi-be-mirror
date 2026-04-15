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

            assert "tidak ditemukan" in response.response.lower()
            assert "basis pengetahuan" in response.response.lower()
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
            context_block="dummy context",
            sources=[],
            enriched_message="Pertanyaan baru",
        )

        mock_rag_adapter = MagicMock()
        mock_rag_adapter.prepare_rag_context.return_value = mock_rag_context

        mock_chat_session = MagicMock()
        mock_chat_session.send_message_async = AsyncMock(
            return_value=MagicMock(text="OK")
        )

        mock_model = MagicMock()
        mock_model.start_chat.return_value = mock_chat_session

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
            mock_model.start_chat.assert_called_once()
            call_kwargs = mock_model.start_chat.call_args.kwargs
            assert len(call_kwargs["history"]) == 2
            assert call_kwargs["history"][0]["role"] == "model"
            assert call_kwargs["history"][1]["role"] == "user"
        # no finally block needed because this used `with` contexts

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
            context_block="dummy context",
            sources=[],
            enriched_message="Cara membuat kue?",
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


def test_returns_strict_domain_fallback_when_no_relevant_context():
    async def _run_test():
        mock_rag_context = RagChatContext(
            context_block="",
            sources=[],
            enriched_message="Apa cuaca hari ini?",
        )

        mock_rag_adapter = MagicMock()
        mock_rag_adapter.prepare_rag_context.return_value = mock_rag_context

        mock_chat_session = MagicMock()
        mock_chat_session.send_message_async = AsyncMock(
            return_value=MagicMock(text="Ini seharusnya tidak dipakai")
        )

        mock_model = MagicMock()
        mock_model.start_chat.return_value = mock_chat_session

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
            service = ChatService()
            request = ChatRequest(message="Apa cuaca hari ini?", history=[])

            response = await service.get_chat_response(request)

            assert "tidak ditemukan" in response.response.lower()
            assert "basis pengetahuan" in response.response.lower()
            assert response.sources == []

    asyncio.run(_run_test())


def test_domain_fallback_records_log():
    """Memastikan domain fallback mencatat log jika log_service disediakan."""

    async def _run_test():
        mock_rag_context = RagChatContext(
            context_block="",
            sources=[],
            enriched_message="Kueri luar domain",
        )
        mock_rag_adapter = MagicMock()
        mock_rag_adapter.prepare_rag_context.return_value = mock_rag_context

        mock_log_service = MagicMock()

        # Tidak butuh mock genai karena stop di fallback
        with (
            patch(
                "core.services.chat_service.RagChatAdapterService",
                return_value=mock_rag_adapter,
            ),
            patch("core.services.chat_service.genai.GenerativeModel"),
        ):
            service = ChatService(log_service=mock_log_service)
            request = ChatRequest(message="Kueri luar domain", history=[])

            await service.get_chat_response(request)

            mock_log_service.record.assert_called_once()
            call_kwargs = mock_log_service.record.call_args[1]
            assert call_kwargs["status"] == "success"
            assert call_kwargs["query"] == "Kueri luar domain"

    asyncio.run(_run_test())


# ──────────────────────────────────────────────
# Kill Switch & Logging Integration Tests (SCRUM-183)
# ──────────────────────────────────────────────
def test_returns_503_when_bot_disabled():
    async def _run_test():
        mock_toggle_service = MagicMock()
        mock_toggle_service.is_enabled.return_value = False

        mock_log_service = MagicMock()

        with (
            patch(
                "core.services.chat_service.RagChatAdapterService",
            ),
            patch("core.services.chat_service.genai.GenerativeModel"),
        ):
            service = ChatService(
                toggle_service=mock_toggle_service,
                log_service=mock_log_service,
            )

            request = ChatRequest(message="Halo", history=[], session_id="sess-test")

            response = await service.get_chat_response(request, client_ip="127.0.0.1")

            assert "sedang tidak aktif" in response.response
            assert response.sources == []

            mock_log_service.record.assert_called_once()
            call_kwargs = mock_log_service.record.call_args
            assert call_kwargs[1]["status"] == "disabled"

    asyncio.run(_run_test())


def test_chat_records_log_on_success():
    async def _run_test():
        mock_rag_context = RagChatContext(
            context_block="Info",
            sources=["link-a"],
            enriched_message="Enriched",
        )

        mock_rag_adapter = MagicMock()
        mock_rag_adapter.prepare_rag_context.return_value = mock_rag_context

        mock_chat_session = MagicMock()
        mock_chat_session.send_message_async = AsyncMock(
            return_value=MagicMock(text="Jawaban")
        )

        mock_model = MagicMock()
        mock_model.start_chat.return_value = mock_chat_session

        mock_toggle_service = MagicMock()
        mock_toggle_service.is_enabled.return_value = True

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
            service = ChatService(
                toggle_service=mock_toggle_service,
                log_service=mock_log_service,
            )

            request = ChatRequest(
                message="Apa beasiswa?",
                history=[],
                session_id="sess-log-ok",
            )

            response = await service.get_chat_response(request, client_ip="10.0.0.1")

            assert response.response == "Jawaban"

            mock_log_service.record.assert_called_once()
            call_kwargs = mock_log_service.record.call_args[1]
            assert call_kwargs["session_id"] == "sess-log-ok"
            assert call_kwargs["client_ip"] == "10.0.0.1"
            assert call_kwargs["query"] == "Apa beasiswa?"
            assert call_kwargs["status"] == "success"
            assert call_kwargs["response_time_ms"] >= 0

    asyncio.run(_run_test())


def test_chat_records_log_on_error():
    async def _run_test():
        mock_rag_adapter = MagicMock()
        mock_rag_adapter.prepare_rag_context.side_effect = Exception("Boom")

        mock_toggle_service = MagicMock()
        mock_toggle_service.is_enabled.return_value = True

        mock_log_service = MagicMock()

        with (
            patch(
                "core.services.chat_service.RagChatAdapterService",
                return_value=mock_rag_adapter,
            ),
            patch("core.services.chat_service.genai.GenerativeModel"),
        ):
            service = ChatService(
                toggle_service=mock_toggle_service,
                log_service=mock_log_service,
            )

            request = ChatRequest(message="Gagal", history=[], session_id="sess-err")

            response = await service.get_chat_response(request, client_ip="192.168.1.1")

            assert "kendala teknis" in response.response

            mock_log_service.record.assert_called_once()
            call_kwargs = mock_log_service.record.call_args[1]
            assert "error:" in call_kwargs["status"]

    asyncio.run(_run_test())


def test_chat_records_api_error_details():
    async def _run_test():
        mock_rag_adapter = MagicMock()
        mock_rag_adapter.prepare_rag_context.side_effect = Exception(
            "Quota Limit Reached Timeout"
        )

        mock_toggle_service = MagicMock()
        mock_toggle_service.is_enabled.return_value = True

        mock_log_service = MagicMock()

        with (
            patch(
                "core.services.chat_service.RagChatAdapterService",
                return_value=mock_rag_adapter,
            ),
            patch("core.services.chat_service.genai.GenerativeModel"),
        ):
            service = ChatService(
                toggle_service=mock_toggle_service,
                log_service=mock_log_service,
            )

            request = ChatRequest(
                message="Gagal API", history=[], session_id="sess-err-api"
            )

            response = await service.get_chat_response(request, client_ip="192.168.1.1")

            assert "kendala teknis" in response.response

            mock_log_service.record.assert_called_once()
            call_kwargs = mock_log_service.record.call_args[1]
            assert "error" in call_kwargs["status"].lower()
            assert "quota limit reached timeout" in call_kwargs["status"].lower()

    asyncio.run(_run_test())


def test_chat_uses_default_services_when_none_provided():
    """ChatService harus tetap bekerja tanpa toggle/log service (backward compatible)."""

    async def _run_test():
        mock_rag_context = RagChatContext(
            context_block="dummy context",
            sources=[],
            enriched_message="Test",
        )

        mock_rag_adapter = MagicMock()
        mock_rag_adapter.prepare_rag_context.return_value = mock_rag_context

        mock_chat_session = MagicMock()
        mock_chat_session.send_message_async = AsyncMock(
            return_value=MagicMock(text="OK")
        )

        mock_model = MagicMock()
        mock_model.start_chat.return_value = mock_chat_session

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
            service = ChatService()

            request = ChatRequest(message="Test", history=[])

            response = await service.get_chat_response(request)

            assert response.response == "OK"

    asyncio.run(_run_test())
