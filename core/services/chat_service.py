import logging

import google.generativeai as genai

from core.config import GEMINI_MODEL_NAME
from core.schemas.chat import ChatRequest, ChatResponse
from core.services.rag_chat_adapter_service import RagChatAdapterService

logger = logging.getLogger(__name__)


class ChatService:
    def __init__(self):
        # Implementasi SCRUM-94 & SCRUM-103: System Instruction yang spesifik
        self.system_instruction = (
            "Kamu adalah HI-FI Bot, asisten virtual resmi Humas Fasilkom UI. "
            "Tugasmu adalah memberikan informasi faktual mengenai jalur masuk, akademik, beasiswa, dan riset. "
            "Batasan: Hanya jawab berdasarkan informasi Fasilkom UI. Jika pertanyaan di luar konteks atau "
            "informasi tidak ditemukan, arahkan user untuk menghubungi Humas Fasilkom UI."
        )

        # Implementasi SCRUM-96: Mengatur batas token dan kreativitas
        self.generation_config = {
            "temperature": 0.2,  # Rendah agar jawaban lebih konsisten dan faktual
            "top_p": 0.95,
            "max_output_tokens": 1024,  # Batasi panjang respons untuk hemat kuota API
        }

        self.model = genai.GenerativeModel(
            model_name=GEMINI_MODEL_NAME,
            system_instruction=self.system_instruction,
            generation_config=self.generation_config,
        )
        self.rag_adapter = RagChatAdapterService()

    async def get_chat_response(self, request: ChatRequest) -> ChatResponse:
        try:
            # Implementasi SCRUM-95: Mengolah history ke format API Gemini
            contents = []
            for msg in request.history:
                # Memastikan role hanya 'user' atau 'model'
                role = "model" if msg.role == "assistant" else "user"
                contents.append({"role": role, "parts": [msg.content]})

            # Ambil informasi dari Neo4j via RagChatAdapterService
            rag_context = self.rag_adapter.prepare_rag_context(
                user_message=request.message, top_k=15
            )

            contents.append({"role": "user", "parts": [rag_context.enriched_message]})

            # Memulai chat session dengan history yang ada
            chat_session = self.model.start_chat(
                history=contents[:-1]
            )  # history dikirim tanpa prompt user yg terakhir

            # Panggil API secara Asinkron dengan menyodorkan prompt user yg terakhir
            response = await chat_session.send_message_async(contents[-1]["parts"][0])

            return ChatResponse(response=response.text, sources=rag_context.sources)

        except Exception as e:
            # Implementasi SCRUM-97: Fallback response jika terjadi gangguan teknis
            logger.error("Error in ChatService: %s", str(e))
            return ChatResponse(
                response="Maaf, saya sedang mengalami kendala teknis. Silakan coba lagi nanti atau hubungi Humas Fasilkom UI.",
                sources=[],
            )
