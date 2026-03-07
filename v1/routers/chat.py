from typing import Annotated

from fastapi import APIRouter, Depends

from core.schemas.chat import ChatRequest, ChatResponse
from core.services.chat_service import ChatService

router = APIRouter(prefix="/chat", tags=["Chatbot"])

_chat_service: ChatService | None = None


def get_chat_service() -> ChatService:
    global _chat_service
    if _chat_service is None:
        _chat_service = ChatService()
    return _chat_service


@router.post("")
async def chat_endpoint(
    payload: ChatRequest,
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> ChatResponse:
    return await service.get_chat_response(payload)
