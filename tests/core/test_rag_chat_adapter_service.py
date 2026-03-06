from unittest.mock import MagicMock

from core.schemas.search import RelatedPage
from core.services.rag_chat_adapter_service import RagChatAdapterService


def _page(title: str, snippet: str, tautan: str | None) -> RelatedPage:
    return RelatedPage(
        title=title,
        tautan=tautan,
        score=0.9,
        labels=["Berita"],
        snippet=snippet,
        matched_by="vector",
    )


class TestRagChatAdapterService:
    def test_build_context_block_and_sources(self):
        fake_search = MagicMock()
        fake_search.advanced_search.return_value = MagicMock(
            results=[
                _page("A", "Info A", "https://a"),
                _page("B", "Info B", "https://a"),
                _page("C", "Info C", "https://c"),
                _page("D", "Info D", None),
            ]
        )

        svc = RagChatAdapterService(search_service=fake_search, default_top_k=15)
        context_block, sources = svc.build_context_block(query="beasiswa")

        fake_search.advanced_search.assert_called_once_with(query="beasiswa", top_k=15)
        assert "Judul: A\nInfo: Info A" in context_block
        assert "Judul: B\nInfo: Info B" in context_block
        assert "Judul: C\nInfo: Info C" in context_block
        assert "Judul: D\nInfo: Info D" in context_block
        assert sources == ["https://a", "https://c"]

    def test_build_context_block_with_override_top_k(self):
        fake_search = MagicMock()
        fake_search.advanced_search.return_value = MagicMock(results=[])

        svc = RagChatAdapterService(search_service=fake_search, default_top_k=15)
        context_block, sources = svc.build_context_block(query="akademik", top_k=7)

        fake_search.advanced_search.assert_called_once_with(query="akademik", top_k=7)
        assert context_block == ""
        assert sources == []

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
        fake_search = MagicMock()
        fake_search.advanced_search.return_value = MagicMock(
            results=[_page("A", "Info A", "https://a")]
        )

        svc = RagChatAdapterService(search_service=fake_search)
        payload = svc.prepare_rag_context("Pertanyaan", top_k=5)

        assert payload.context_block == "Judul: A\nInfo: Info A"
        assert payload.sources == ["https://a"]
        assert "Pertanyaan User: Pertanyaan" in payload.enriched_message
