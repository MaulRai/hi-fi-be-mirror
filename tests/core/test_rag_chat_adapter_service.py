import math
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
    def test_row_score_invalid_returns_zero(self):
        assert math.isclose(
            RagChatAdapterService._row_score({"score": "bad-number"}), 0.0
        )
        assert math.isclose(RagChatAdapterService._row_score({"score": object()}), 0.0)
        assert math.isclose(
            RagChatAdapterService._row_score({"score": "bad-number"}), 0.0
        )
        assert math.isclose(RagChatAdapterService._row_score({"score": object()}), 0.0)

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

    def test_build_enriched_message_multilingual(self):
        # AC (4): Support for original language response
        # Pass a mock connection to avoid Neo4j env validation in CI
        adapter = RagChatAdapterService(neo4j_connection=MagicMock())
        result = adapter.build_enriched_message(
            user_message="Translated",
            context_block="Context",
            original_message="Original",
            language="English",
        )
        assert "Pertanyaan Asli (English): Original" in result
        assert (
            "INSTRUKSI PENTING: Jawablah pertanyaan di atas menggunakan English."
            in result
        )

    def test_prepare_rag_context_full(self):
        fake_conn = MagicMock()
        fake_conn.run_query.return_value = [_row("Info A", "https://a", ["Semester 6"])]

        svc = RagChatAdapterService(neo4j_connection=fake_conn)
        payload = svc.prepare_rag_context("Pertanyaan", top_k=5)

        assert payload.context_block == "Judul: Semester 6\nInfo: Info A"
        assert payload.sources == ["https://a"]
        assert "Pertanyaan User: Pertanyaan" in payload.enriched_message

    def test_build_context_block_filters_by_min_score(self):
        fake_conn = MagicMock()
        fake_conn.run_query.return_value = [
            {
                "chunk_id": "id-1",
                "chunk": "Info relevan",
                "link": "https://rel",
                "tags": ["Beasiswa"],
                "score": 0.92,
            },
            {
                "chunk_id": "id-2",
                "chunk": "Info tidak relevan",
                "link": "https://irrel",
                "tags": ["Lainnya"],
                "score": 0.31,
            },
        ]

        svc = RagChatAdapterService(neo4j_connection=fake_conn, default_top_k=15)
        context_block, sources = svc.build_context_block(query="beasiswa")

        assert "Info relevan" in context_block
        assert "Info tidak relevan" not in context_block
        assert sources == ["https://rel"]

    def test_build_context_block_returns_empty_when_all_below_threshold(self):
        fake_conn = MagicMock()
        fake_conn.run_query.return_value = [
            {
                "chunk_id": "id-1",
                "chunk": "Noise A",
                "link": "https://noise-a",
                "tags": ["Noise"],
                "score": 0.22,
            },
            {
                "chunk_id": "id-2",
                "chunk": "Noise B",
                "link": "https://noise-b",
                "tags": ["Noise"],
                "score": 0.27,
            },
        ]

        svc = RagChatAdapterService(neo4j_connection=fake_conn, default_top_k=15)
        context_block, sources = svc.build_context_block(query="hal di luar domain")

        assert context_block == ""
        assert sources == []

    def test_build_context_block_prunes_to_top_k_relevant_chunks(self):
        fake_conn = MagicMock()
        fake_conn.run_query.return_value = [
            {
                "chunk_id": "id-1",
                "chunk": "Info 1",
                "link": "https://1",
                "tags": ["Tag 1"],
                "score": 0.95,
            },
            {
                "chunk_id": "id-2",
                "chunk": "Info 2",
                "link": "https://2",
                "tags": ["Tag 2"],
                "score": 0.90,
            },
            {
                "chunk_id": "id-3",
                "chunk": "Info 3",
                "link": "https://3",
                "tags": ["Tag 3"],
                "score": 0.88,
            },
        ]

        svc = RagChatAdapterService(neo4j_connection=fake_conn, default_top_k=15)
        context_block, sources = svc.build_context_block(query="akademik", top_k=2)

        assert "Info 1" in context_block
        assert "Info 2" in context_block
        assert "Info 3" not in context_block
        assert sources == ["https://1", "https://2"]

    def test_append_context_if_fit_returns_false_when_exceeds_max_chars(self):
        svc = RagChatAdapterService(
            neo4j_connection=MagicMock(),
            max_context_chars=10,
        )

        appended, next_length = svc._append_context_if_fit(
            context_texts=["existing"],
            section_text="this is too long",
            current_length=8,
        )

        assert appended is False
        assert next_length == 8

    def test_build_context_block_breaks_when_section_does_not_fit(self):
        fake_conn = MagicMock()
        fake_conn.run_query.return_value = [
            _row("AAAA", "https://a", ["Tag A"]),
            _row("BBBBBBBBBBBB", "https://b", ["Tag B"]),
        ]

        svc = RagChatAdapterService(
            neo4j_connection=fake_conn,
            max_context_chars=32,
        )
        context_block, sources = svc.build_context_block(query="x", top_k=5)

        assert context_block == "Judul: Tag A\nInfo: AAAA"
        assert sources == ["https://a"]

    def test_row_score_handles_invalid_types(self):
        svc = RagChatAdapterService(neo4j_connection=MagicMock())
        # ValueError case (implicitly handled by float conversion try-except)
        assert math.isclose(svc._row_score({"score": "abc"}), 0.0)
        # TypeError case
        assert math.isclose(svc._row_score({"score": []}), 0.0)

    def test_build_context_block_obeys_max_chars_limit(self):
        fake_conn = MagicMock()
        fake_conn.run_query.return_value = [
            {
                "chunk": "Info A",
                "score": 1.0,
                "tags": ["Tag A"],
                "link": "https://a",
            },
            {
                "chunk": "Info B yang sangat panjang",
                "score": 0.9,
                "tags": ["Tag B"],
                "link": "https://b",
            },
        ]
        # Limit 50 agar Info A muat (25 chars), tapi A + B tidak muat
        svc = RagChatAdapterService(neo4j_connection=fake_conn, max_context_chars=50)
        context_block, sources = svc.build_context_block("test")

        assert "Info A" in context_block
        assert "Info B" not in context_block
        assert "https://a" in sources
        assert "https://b" not in sources
