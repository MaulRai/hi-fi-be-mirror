from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.services.rag_chat_adapter_service import RagChatContext
from v1.routers.chatbot_context_playground import get_chat_service, router


class _FakeRagAdapter:
    def __init__(self, rag_context: RagChatContext) -> None:
        self._rag_context = rag_context
        self.last_call: dict = {}

    def prepare_rag_context(
        self, user_message: str, top_k: int | None = None
    ) -> RagChatContext:
        self.last_call = {"user_message": user_message, "top_k": top_k}
        return self._rag_context


class _FakeChatService:
    def __init__(self, rag_context: RagChatContext) -> None:
        self.rag_adapter = _FakeRagAdapter(rag_context)


def _make_client(fake_service: _FakeChatService) -> TestClient:
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_chat_service] = lambda: fake_service
    return TestClient(app)


def test_simulate_chat_context_with_rag_context_would_call_llm():
    fake_service = _FakeChatService(
        RagChatContext(
            context_block="Judul: Beasiswa\nInfo: Info penting",
            sources=["https://cs.ui.ac.id/beasiswa"],
            enriched_message="ENRICHED PROMPT",
        )
    )
    client = _make_client(fake_service)

    response = client.post(
        "/chatbot-context-playground/simulate",
        json={
            "message": "Ada info beasiswa?",
        },
    )

    assert response.status_code == 200
    payload = response.json()

    assert fake_service.rag_adapter.last_call == {
        "user_message": "Ada info beasiswa?",
        "top_k": 15,
    }

    assert payload["context"] == "Judul: Beasiswa\nInfo: Info penting"
    assert isinstance(payload["latency_ms"], float)
    assert payload["latency_ms"] >= 0.0


def test_simulate_chat_context_without_context_returns_fallback():
    fake_service = _FakeChatService(
        RagChatContext(
            context_block="   ",
            sources=[],
            enriched_message="   ",
        )
    )
    client = _make_client(fake_service)

    response = client.post(
        "/chatbot-context-playground/simulate",
        json={
            "message": "Topik random di luar domain",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["context"] == "   "
    assert isinstance(payload["latency_ms"], float)
    assert payload["latency_ms"] >= 0.0


def test_simulate_chat_context_validation_error():
    fake_service = _FakeChatService(
        RagChatContext(context_block="x", sources=[], enriched_message="x")
    )
    client = _make_client(fake_service)

    response = client.post(
        "/chatbot-context-playground/simulate",
        json={"message": ""},
    )

    assert response.status_code == 422
