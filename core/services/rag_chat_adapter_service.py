from dataclasses import dataclass
from typing import Any

from core.config import RAG_CHAT_MAX_CONTEXT_CHARS, RAG_CHAT_MIN_SCORE
from core.database.neo4j_connection import Neo4jConnection, get_neo4j_connection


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
        self,
        neo4j_connection: Neo4jConnection | None = None,
        default_top_k: int = 15,
        min_relevance_score: float = RAG_CHAT_MIN_SCORE,
        max_context_chars: int = RAG_CHAT_MAX_CONTEXT_CHARS,
    ):
        self.neo4j_connection = neo4j_connection or get_neo4j_connection()
        self.default_top_k = default_top_k
        self.min_relevance_score = min_relevance_score
        self.max_context_chars = max_context_chars

    @staticmethod
    def _row_score(row: dict[str, Any]) -> float:
        try:
            return float(row.get("score", 0.0))
        except (TypeError, ValueError):
            return 0.0

    def _is_relevant_row(self, row: dict[str, Any]) -> bool:
        threshold = max(self.min_relevance_score, 0.5)
        return self._row_score(row) >= threshold

    @staticmethod
    def _build_section_text(row: dict[str, Any]) -> str:
        chunk_text = str(row.get("chunk", "")).strip()
        if not chunk_text:
            return ""

        tags = row.get("tags", [])
        first_tag = tags[0] if isinstance(tags, list) and tags else "Chat Chunk"
        return f"Judul: {first_tag}\nInfo: {chunk_text}"

    def _append_context_if_fit(
        self,
        context_texts: list[str],
        section_text: str,
        current_length: int,
    ) -> tuple[bool, int]:
        if not section_text:
            return False, current_length

        projected_length = current_length + len(section_text)
        if context_texts:
            projected_length += 2

        if projected_length > self.max_context_chars:
            return False, current_length

        context_texts.append(section_text)
        return True, projected_length

    @staticmethod
    def _extract_source_link(row: dict[str, Any]) -> str:
        raw_link = row.get("link")
        return raw_link.strip() if isinstance(raw_link, str) else ""

    def _retrieve_chunk_rows(self, query: str, top_k: int) -> list[dict[str, Any]]:
        # Query exclusively the Chat* graph (ChatChunk/ChatTag/ChatSource).
        query_cypher = """
        CALL {
            CALL db.index.fulltext.queryNodes('chat_chunk_text_idx', $query_text)
            YIELD node, score
            WITH node, score
            WHERE node:ChatChunk
            RETURN node AS c, score AS score

            UNION

            CALL db.index.fulltext.queryNodes('chat_tag_text_idx', $query_text)
            YIELD node, score
            WITH node, score
            WHERE node:ChatTag
            MATCH (c:ChatChunk)-[:HAS_TAG]->(node)
            RETURN c AS c, score AS score
        }
        WITH c, max(score) AS rank_score
        OPTIONAL MATCH (c)-[:FROM_SOURCE]->(s:ChatSource)
        OPTIONAL MATCH (c)-[:HAS_TAG]->(t:ChatTag)
        RETURN
            coalesce(c.chunk_id, '') AS chunk_id,
            coalesce(c.chunk, '') AS chunk,
            coalesce(s.link, c.link, '') AS link,
            [tag IN collect(DISTINCT coalesce(t.display_name, t.name, '')) WHERE tag <> ''] AS tags,
            rank_score AS score
        ORDER BY rank_score DESC
        LIMIT $limit
        """
        return self.neo4j_connection.run_query(
            query_cypher,
            {"query_text": query, "limit": top_k},
        )

    def build_context_block(
        self, query: str, top_k: int | None = None
    ) -> tuple[str, list[str]]:
        effective_top_k = top_k if top_k is not None else self.default_top_k
        rows = self._retrieve_chunk_rows(query=query, top_k=effective_top_k)

        context_texts: list[str] = []
        sources: list[str] = []
        current_length = 0

        sorted_rows = sorted(rows, key=self._row_score, reverse=True)

        for row in sorted_rows:
            if not self._is_relevant_row(row):
                continue

            section_text = self._build_section_text(row)
            appended, next_length = self._append_context_if_fit(
                context_texts=context_texts,
                section_text=section_text,
                current_length=current_length,
            )
            if not section_text:
                continue
            if not appended:
                break

            current_length = next_length

            source_link = self._extract_source_link(row)
            if source_link and source_link not in sources:
                sources.append(source_link)

            if len(context_texts) >= effective_top_k:
                break

        return "\n\n".join(context_texts), sources

    @staticmethod
    def build_enriched_message(
        user_message: str,
        context_block: str,
        original_message: str | None = None,
        language: str = "Indonesian",
    ) -> str:
        if not context_block:
            return user_message
        base_prompt = (
            "Konteks Informasi dari sistem Database Fasilkom UI:\n"
            f"{context_block}\n\n"
            "INSTRUKSI KUAT: Tolong jawab pertanyaan di bawah ini HANYA berdasarkan konteks di atas. "
            "Jangan mengarang jawaban jika informasi tidak tersedia dalah konteks.\n\n"
        )
        # Security (A03: Injection): Use a clean structure to pass user query
        if original_message and language.lower() not in [
            "indonesian",
            "bahasa indonesia",
        ]:
            # AC (4): Support for original language response
            content = (
                f"Pertanyaan User (terjemahan): {user_message}\n"
                f"Pertanyaan Asli ({language}): {original_message}\n"
                f"INSTRUKSI PENTING: Jawablah pertanyaan di atas menggunakan {language}."
            )
        else:
            content = f"Pertanyaan User: {user_message}"
        return base_prompt + content

    def prepare_rag_context(
        self,
        user_message: str,
        top_k: int | None = None,
        original_message: str | None = None,
        language: str = "Indonesian",
    ) -> RagChatContext:
        """
        Prepares context for RAG with support for original language metadata.
        """
        context_block, sources = self.build_context_block(
            query=user_message, top_k=top_k
        )
        enriched_message = self.build_enriched_message(
            user_message, context_block, original_message, language
        )
        return RagChatContext(
            context_block=context_block,
            sources=sources,
            enriched_message=enriched_message,
        )
