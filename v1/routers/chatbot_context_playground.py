import time
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from core.services.chat_service import ChatService
from v1.routers.chat import get_chat_service

router = APIRouter(
    prefix="/chatbot-context-playground", tags=["Chatbot Context Playground"]
)


class ChatContextPlaygroundRequest(BaseModel):
    message: str = Field(..., min_length=1)


@router.post("/simulate")
def simulate_chat_context(
    payload: ChatContextPlaygroundRequest,
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> dict:
    started_at = time.perf_counter()
    rag_context = service.rag_adapter.prepare_rag_context(
        user_message=payload.message, top_k=15
    )
    latency_ms = (time.perf_counter() - started_at) * 1000
    return {
        "context": rag_context.context_block,
        "latency_ms": round(latency_ms, 3),
    }
