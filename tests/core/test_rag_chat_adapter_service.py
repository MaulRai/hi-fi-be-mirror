from unittest.mock import MagicMock

from core.services.rag_chat_adapter_service import RagChatAdapterService


def _row(chunk: str, link: str | None, tags: list[str] | None = None) -> dict:
    return {
        "chunk_id": "id-1",
        "chunk": chunk,
        "link": link,
        "tags": tags or [],
        "score": 1.0,
    }


class TestRagChatAdapterService:
    def test_build_context_block_and_sources(self):
        fake_conn = MagicMock()
        fake_conn.run_query.return_value = [
            _row("Info A", "https://a", ["Semester 6"]),
            _row("Info B", "https://a", ["Kurikulum"]),
            _row("Info C", "https://c", []),
            _row("Info D", None, ["Tag X"]),
        ]

        svc = RagChatAdapterService(neo4j_connection=fake_conn, default_top_k=15)
        context_block, sources = svc.build_context_block(query="beasiswa")

        fake_conn.run_query.assert_called_once()
        params = fake_conn.run_query.call_args.args[1]
        assert params == {"query_text": "beasiswa", "limit": 15}
        assert "Judul: Semester 6\nInfo: Info A" in context_block
        assert "Judul: Kurikulum\nInfo: Info B" in context_block
        assert "Judul: Chat Chunk\nInfo: Info C" in context_block
        assert "Judul: Tag X\nInfo: Info D" in context_block
        assert sources == ["https://a", "https://c"]

    def test_build_context_block_with_override_top_k(self):
        fake_conn = MagicMock()
        fake_conn.run_query.return_value = []

        svc = RagChatAdapterService(neo4j_connection=fake_conn, default_top_k=15)
        context_block, sources = svc.build_context_block(query="akademik", top_k=7)

        fake_conn.run_query.assert_called_once()
        params = fake_conn.run_query.call_args.args[1]
        assert params == {"query_text": "akademik", "limit": 7}
        assert context_block == ""
        assert sources == []

    def test_build_context_block_skips_empty_chunk_rows(self):
        fake_conn = MagicMock()
        fake_conn.run_query.return_value = [
            _row("", "https://ignored", ["Ignored"]),
            _row("  ", "https://ignored2", ["Ignored"]),
            _row("Valid chunk", "https://ok", ["Kurikulum"]),
        ]

        svc = RagChatAdapterService(neo4j_connection=fake_conn)
        context_block, sources = svc.build_context_block("semester 6")

        assert context_block == "Judul: Kurikulum\nInfo: Valid chunk"
        assert sources == ["https://ok"]

    def test_build_enriched_message_without_context(self):
        message = RagChatAdapterService.build_enriched_message("Halo", "")
        assert message == "Halo"

    def test_build_enriched_message_with_context(self):
        context = "Judul: A\nInfo: Info A"
        message = RagChatAdapterService.build_enriched_message("Apa itu A?", context)
        assert "Konteks Informasi dari sistem Database Fasilkom UI" in message
        assert context in message
        assert "Pertanyaan User: Apa itu A?" in message

    def test_prepare_rag_context(self):
        fake_conn = MagicMock()
        fake_conn.run_query.return_value = [_row("Info A", "https://a", ["Semester 6"])]

        svc = RagChatAdapterService(neo4j_connection=fake_conn)
        payload = svc.prepare_rag_context("Pertanyaan", top_k=5)

        assert payload.context_block == "Judul: Semester 6\nInfo: Info A"
        assert payload.sources == ["https://a"]
        assert "Pertanyaan User: Pertanyaan" in payload.enriched_message
