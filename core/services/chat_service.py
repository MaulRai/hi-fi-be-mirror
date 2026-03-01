import google.generativeai as genai
from core.config import GEMINI_MODEL_NAME
from core.schemas.chat import ChatRequest, ChatResponse
from core.services.search_service import get_search_service

class ChatService:
    def __init__(self):
        # Implementasi SCRUM-94 & SCRUM-103: System Instruction yang spesifik
        self.system_instruction = (
            "Kamu adalah HI-FI Bot, asisten virtual resmi Humas Fasilkom UI. "
            "Tugasmu adalah memberikan informasi faktual mengenai jalur masuk, akademik, beasiswa, dan riset. "
            "Batasan: Hanya jawab berdasarkan informasi Fasilkom UI. Jika pertanyaan di luar konteks atau "
            "informasi tidak ditemukan, arahkan user untuk menggunakan Semantic Search atau hubungi Humas."
        )
        
        # Implementasi SCRUM-96: Mengatur batas token dan kreativitas
        self.generation_config = {
            "temperature": 0.2, # Rendah agar jawaban lebih konsisten dan faktual
            "top_p": 0.95,
            "max_output_tokens": 1024, # Batasi panjang respons untuk hemat kuota API
        }

        self.model = genai.GenerativeModel(
            model_name=GEMINI_MODEL_NAME,
            system_instruction=self.system_instruction,
            generation_config=self.generation_config
        )
    
    async def get_chat_response(self, request: ChatRequest) -> ChatResponse:
        try:
            # Implementasi SCRUM-95: Mengolah history ke format API Gemini
            contents = []
            for msg in request.history:
                # Memastikan role hanya 'user' atau 'model' sesuai dokumentasi Google
                role = "model" if msg.role == "assistant" else "user"
                contents.append({"role": role, "parts": [msg.content]})
            
            # Implementasi RAG: Ambil informasi dari Neo4j via SearchService
            search_svc = get_search_service()
            search_result = search_svc.advanced_search(query=request.message, top_k=15)
            
            context_texts = []
            extracted_sources = []
            
            for item in search_result.results:
                context_texts.append(f"Judul: {item.title}\nInfo: {item.snippet}")
                if item.tautan and item.tautan not in extracted_sources:
                    extracted_sources.append(item.tautan)
            
            context_block = "\n\n".join(context_texts)
            
            # Modifikasi pesan terakhir dari user agar terselip informasi dari database
            if context_block:
                enriched_message = (
                    f"Konteks Informasi dari sistem Database Fasilkom UI:\n"
                    f"{context_block}\n\n"
                    f"Tolong jawab pertanyaan di bawah ini dengan berpegang prioritas utama pada konteks di atas:\n"
                    f"Pertanyaan User: {request.message}"
                )
            else:
                enriched_message = request.message
                
            contents.append({"role": "user", "parts": [enriched_message]})
            
            # Memulai chat session dengan history yang ada
            chat_session = self.model.start_chat(history=contents[:-1]) # history dikirim tanpa prompt user yg terakhir
            
            # Panggil API secara Asinkron dengan menyodorkan prompt user yg terakhir
            response = await chat_session.send_message_async(contents[-1]["parts"][0])
            
            return ChatResponse(
                response=response.text,
                sources=extracted_sources
            )
            
        except Exception as e:
            # Implementasi SCRUM-97: Fallback response jika terjadi gangguan teknis
            print(f"Error in ChatService: {str(e)}")
            return ChatResponse(
                response="Maaf, saya sedang mengalami kendala teknis. Silakan coba lagi nanti atau gunakan Semantic Search.",
                sources=[]
            )