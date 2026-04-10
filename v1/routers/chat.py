from typing import Annotated

from fastapi import APIRouter, Depends, Request

from core.database.postgres_connection import get_pg_connection
from core.schemas.chat import ChatRequest, ChatResponse
from core.schemas.quick_prompt import QuickPromptResponse
from core.services.chat_service import ChatService
from core.services.quick_prompt_service import QuickPromptService
from v1.routers.chat_admin import get_log_service, get_toggle_service

router = APIRouter(prefix="/chat", tags=["Chatbot"])

_chat_service: ChatService | None = None
_quick_prompt_service: QuickPromptService | None = None


def get_quick_prompt_service() -> QuickPromptService:
    global _quick_prompt_service
    if _quick_prompt_service is None:
        _quick_prompt_service = QuickPromptService(get_pg_connection())
    return _quick_prompt_service


def get_chat_service() -> ChatService:
    global _chat_service
    if _chat_service is None:
        _chat_service = ChatService(
            toggle_service=get_toggle_service(),
            log_service=get_log_service(),
        )
    return _chat_service


@router.get("/quick-prompts")
def get_quick_prompts(
    service: Annotated[QuickPromptService, Depends(get_quick_prompt_service)],
) -> QuickPromptResponse:
    """Ambil 3 pertanyaan cepat awal."""
    return QuickPromptResponse(prompts=service.get_prompts())


@router.post("")
async def chat_endpoint(
    request: Request,
    payload: ChatRequest,
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> ChatResponse:
    client_ip = request.client.host if request.client else "unknown"
    return await service.get_chat_response(payload, client_ip=client_ip)
