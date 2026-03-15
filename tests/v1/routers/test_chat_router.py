import asyncio
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.schemas.chat import ChatRequest, ChatResponse
from v1.routers.chat import get_chat_service, router


class FakeChatService:
    async def get_chat_response(
        self, request: ChatRequest, client_ip: str = "unknown"
    ) -> ChatResponse:
        await asyncio.sleep(0)
        return ChatResponse(
            response="Ini balasan mock dari AI", sources=["https://example.com/mock"]
        )


def test_chat_endpoint_success():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_chat_service] = lambda: FakeChatService()

    client = TestClient(app)
    response = client.post(
        "/chat",
        json={
            "message": "Halo AI, apa kabar?",
            "session_id": "tester-123",
            "history": [],
        },
    )

    assert response.status_code == 200, f"Expected 200, got {response.status_code}"
    payload = response.json()
    assert payload["response"] == "Ini balasan mock dari AI"
    assert "https://example.com/mock" in payload["sources"]


def test_chat_endpoint_validation_error():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_chat_service] = lambda: FakeChatService()

    client = TestClient(app)
    response = client.post("/chat", json={"message": ""})

    assert response.status_code == 422


@patch("core.services.chat_service.RagChatAdapterService")
@patch("core.services.chat_service.genai.GenerativeModel")
def test_get_chat_service_instantiation(mock_genai, mock_rag):
    import v1.routers.chat as chat_module
    from v1.routers.chat import get_chat_service

    chat_module._chat_service = None

    service1 = get_chat_service()
    assert service1 is not None

    service2 = get_chat_service()
    assert service1 is service2
