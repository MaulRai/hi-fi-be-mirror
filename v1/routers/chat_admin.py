from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from core.database.postgres_connection import get_pg_connection
from core.middleware.admin_auth import verify_admin
from core.schemas.admin import (
    LogExportRequest,
    LogListResponse,
    ToggleRequest,
    ToggleStatusResponse,
)
from core.schemas.quick_prompt import QuickPromptResponse, QuickPromptUpdateRequest
from core.services.chatbot_log_service import ChatbotLogService
from core.services.chatbot_toggle_service import ChatbotToggleService
from core.services.quick_prompt_service import QuickPromptService

router = APIRouter(
    prefix="/v1/chat/admin",
    tags=["Chatbot Admin"],
    dependencies=[Depends(verify_admin)],
)

# Global instances (Singletons)
_toggle_service: ChatbotToggleService | None = None
_quick_prompt_service: QuickPromptService | None = None
_log_service: ChatbotLogService | None = None


def get_quick_prompt_service() -> QuickPromptService:
    global _quick_prompt_service
    if _quick_prompt_service is None:
        _quick_prompt_service = QuickPromptService(get_pg_connection())
    return _quick_prompt_service


def get_toggle_service() -> ChatbotToggleService:
    global _toggle_service
    if _toggle_service is None:
        _toggle_service = ChatbotToggleService(get_pg_connection())
    return _toggle_service


def get_log_service() -> ChatbotLogService:
    global _log_service
    if _log_service is None:
        _log_service = ChatbotLogService(get_pg_connection())
    return _log_service


@router.put("/quick-prompts")
def update_quick_prompts(
    payload: QuickPromptUpdateRequest,
    service: Annotated[QuickPromptService, Depends(get_quick_prompt_service)],
) -> QuickPromptResponse:
    """Update 3 pertanyaan cepat awal."""
    updated = service.update_prompts(payload.prompts)
    return QuickPromptResponse(prompts=updated)


@router.post("/toggle")
def toggle_chatbot(
    payload: ToggleRequest,
    service: Annotated[ChatbotToggleService, Depends(get_toggle_service)],
) -> ToggleStatusResponse:
    """Menyalakan atau mematikan layanan chatbot secara real-time."""
    return service.toggle(enabled=payload.enabled)


@router.get("/status")
def get_chatbot_status(
    service: Annotated[ChatbotToggleService, Depends(get_toggle_service)],
) -> ToggleStatusResponse:
    """Melihat status aktif/nonaktif chatbot saat ini."""
    return service.get_status()


@router.get("/logs")
def get_logs(
    service: Annotated[ChatbotLogService, Depends(get_log_service)],
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
) -> LogListResponse:
    """Melihat riwayat penggunaan chatbot dengan paginasi."""
    return service.get_logs(page=page, limit=limit)


@router.get("/logs/export")
def export_logs(
    params: Annotated[LogExportRequest, Depends()],
    service: Annotated[ChatbotLogService, Depends(get_log_service)],
) -> StreamingResponse:
    """Ekspor log penggunaan chatbot berdasarkan rentang tanggal menggunakan tipe StreamingResponse."""
    generator = service.export_generator(
        start_date=params.start_date,
        end_date=params.end_date,
        fmt=params.format,
    )
    media_type = "text/csv" if params.format == "csv" else "application/json"
    filename = f"chatbot_logs_{params.start_date:%Y%m%d}_{params.end_date:%Y%m%d}.{params.format}"

    return StreamingResponse(
        generator,
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
