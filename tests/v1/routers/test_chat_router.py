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


def test_chat_endpoint_long_message_success():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_chat_service] = lambda: FakeChatService()

    client = TestClient(app)
    # 4900 chars is within 5000 limit
    long_msg = "A" * 4900
    response = client.post(
        "/chat",
        json={"message": long_msg, "history": []},
    )

    assert response.status_code == 200
    assert response.json()["response"] == "Ini balasan mock dari AI"


def test_chat_endpoint_too_long_message_rejected():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_chat_service] = lambda: FakeChatService()

    client = TestClient(app)
    # 5001 chars is over 5000 limit
    too_long_msg = "A" * 5001
    response = client.post(
        "/chat",
        json={"message": too_long_msg, "history": []},
    )

    assert response.status_code == 422
    # Ensure it's a length error
    errors = response.json()["detail"]
    assert any("at most 5000 characters" in e["msg"] for e in errors)


def test_chat_endpoint_invalid_characters_rejected():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_chat_service] = lambda: FakeChatService()
    client = TestClient(app)
    response = client.post(
        "/chat",
        json={"message": "SELECT * FROM admin;", "history": []},
    )
    assert response.status_code == 422
