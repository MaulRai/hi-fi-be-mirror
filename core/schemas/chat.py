from typing import List, Optional

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: str = Field(..., description="Role pengirim: 'user' atau 'model'")
    content: str = Field(..., description="Isi pesan")


class ChatRequest(BaseModel):
    session_id: Optional[str] = Field(
        None, description="ID Sesi untuk logging percakapan"
    )
    message: str = Field(
        ...,
        min_length=1,
        max_length=5000,
        pattern=r"^[a-zA-Z0-9\s.,?@+\-\/\'\"()]+$",
        description="Pesan terbaru dari user",
    )
    history: List[ChatMessage] = Field(
        default=[], description="Riwayat pesan sebelumnya untuk konteks"
    )


class ChatResponse(BaseModel):
    response: str = Field(..., description="Jawaban dari asisten AI")
    sources: List[str] = Field(
        default=[], description="Daftar link sumber informasi yang relevan"
    )
