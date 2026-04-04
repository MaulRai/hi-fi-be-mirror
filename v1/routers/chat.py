from typing import Annotated

from fastapi import APIRouter, Depends, Request

from core.schemas.chat import ChatRequest, ChatResponse
from core.services.chat_service import ChatService
from v1.routers.chat_admin import _log_service, get_toggle_service

router = APIRouter(prefix="/chat", tags=["Chatbot"])

_chat_service: ChatService | None = None


def get_chat_service() -> ChatService:
    global _chat_service
    if _chat_service is None:
        _chat_service = ChatService(
            toggle_service=get_toggle_service(),
            log_service=_log_service,
        )
    return _chat_service


@router.post("")
async def chat_endpoint(
    request: Request,
    payload: ChatRequest,
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> ChatResponse:
    client_ip = request.client.host if request.client else "unknown"
    return await service.get_chat_response(payload, client_ip=client_ip)
