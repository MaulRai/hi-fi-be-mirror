from dataclasses import dataclass

from core.services.search_service import SearchService, get_search_service


@dataclass(frozen=True)
class RagChatContext:
    context_block: str
    sources: list[str]
    enriched_message: str


class RagChatAdapterService:
    """Prepare retrieval context for chatbot prompts.

    This service is intentionally standalone so it can be integrated in a later
    task without changing the current ChatService behavior now.
    """

    def __init__(
        self, search_service: SearchService | None = None, default_top_k: int = 15
    ):
        self.search_service = search_service or get_search_service()
        self.default_top_k = default_top_k

    def build_context_block(
        self, query: str, top_k: int | None = None
    ) -> tuple[str, list[str]]:
        search_result = self.search_service.advanced_search(
            query=query,
            top_k=top_k if top_k is not None else self.default_top_k,
        )

        context_texts: list[str] = []
        sources: list[str] = []

        for item in search_result.results:
            context_texts.append(f"Judul: {item.title}\nInfo: {item.snippet}")
            if item.tautan and item.tautan not in sources:
                sources.append(item.tautan)

        return "\n\n".join(context_texts), sources

    @staticmethod
    def build_enriched_message(user_message: str, context_block: str) -> str:
        if not context_block:
            return user_message

        return (
            "Konteks Informasi dari sistem Database Fasilkom UI:\n"
            f"{context_block}\n\n"
            "Tolong jawab pertanyaan di bawah ini dengan berpegang prioritas utama pada konteks di atas:\n"
            f"Pertanyaan User: {user_message}"
        )

    def prepare_rag_context(
        self, user_message: str, top_k: int | None = None
    ) -> RagChatContext:
        context_block, sources = self.build_context_block(
            query=user_message, top_k=top_k
        )
        enriched_message = self.build_enriched_message(user_message, context_block)
        return RagChatContext(
            context_block=context_block,
            sources=sources,
            enriched_message=enriched_message,
        )
