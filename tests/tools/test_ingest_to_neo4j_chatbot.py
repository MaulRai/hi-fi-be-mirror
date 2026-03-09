import os
import runpy
import sys
from pathlib import Path
from unittest.mock import MagicMock, mock_open, patch

import pytest

# Mock external dependencies before importing the module under test.
sys.modules["langchain_community"] = MagicMock()
sys.modules["langchain_community.graphs"] = MagicMock()
sys.modules["langchain_community.graphs"].Neo4jGraph = MagicMock()  # type: ignore
sys.modules["langchain_huggingface"] = MagicMock()
sys.modules["langchain_huggingface"].HuggingFaceEmbeddings = MagicMock()  # type: ignore
sys.modules["dotenv"] = MagicMock()

TOOLS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "tools",
)
sys.path.append(TOOLS_DIR)

import tools.ingest_to_neo4j_chatbot as ingest_chatbot  # noqa: E402


class TestIngestToNeo4jChatbot:
    def test_build_chunk_id_is_deterministic(self):
        first = ingest_chatbot._build_chunk_id("https://a", "chunk")
        second = ingest_chatbot._build_chunk_id("https://a", "chunk")
        third = ingest_chatbot._build_chunk_id("https://a", "chunk2")

        assert first == second
        assert first != third

    def test_normalize_tags(self):
        tags = ingest_chatbot._normalize_tags(
            [" AI ", "ai", "Data", "", "  ", 123, None]
        )
        assert tags == ["AI", "Data"]

        assert ingest_chatbot._normalize_tags("not-a-list") == []

    @patch("tools.ingest_to_neo4j_chatbot.embeddings")
    @patch("tools.ingest_to_neo4j_chatbot.graph")
    def test_ingest_chat_chunk_success(self, mock_graph, mock_embeddings):
        mock_embeddings.embed_query.return_value = [0.1, 0.2]
        payload = {
            "link": "https://cs.ui.ac.id/sarjana-kecerdasan-artifisial/",
            "tags": ["Program Studi", "AI", "ai"],
            "chunk": "Program Studi Sarjana Kecerdasan Artifisial",
        }

        ok = ingest_chatbot.ingest_chat_chunk(payload)

        assert ok is True
        mock_embeddings.embed_query.assert_called_once_with(
            "Program Studi Sarjana Kecerdasan Artifisial"
        )
        mock_graph.query.assert_called_once()

        query, params = mock_graph.query.call_args.args
        assert "MERGE (s:ChatSource {link: $link})" in query
        assert "MERGE (c:ChatChunk {chunk_id: $chunk_id})" in query
        assert "MERGE (c)-[:FROM_SOURCE]->(s)" in query
        assert "MERGE (c)-[:HAS_TAG]->(t)" in query
        assert params["link"] == payload["link"]
        assert params["chunk"] == payload["chunk"]
        assert params["embedding"] == [0.1, 0.2]
        assert params["tags"] == ["Program Studi", "AI"]
        assert isinstance(params["chunk_id"], str)
        assert len(params["chunk_id"]) == 40

    @patch("tools.ingest_to_neo4j_chatbot.embeddings")
    @patch("tools.ingest_to_neo4j_chatbot.graph")
    def test_ingest_chat_chunk_skips_when_required_fields_missing(
        self, mock_graph, mock_embeddings
    ):
        assert ingest_chatbot.ingest_chat_chunk({"link": "", "chunk": "abc"}) is False
        assert (
            ingest_chatbot.ingest_chat_chunk({"link": "https://x", "chunk": ""})
            is False
        )

        mock_embeddings.embed_query.assert_not_called()
        mock_graph.query.assert_not_called()

    @patch("tools.ingest_to_neo4j_chatbot.graph")
    def test_create_chatbot_indexes_runs_all_queries(self, mock_graph):
        ingest_chatbot.create_chatbot_indexes()

        assert mock_graph.query.call_count == 6
        executed = "\n".join(call.args[0] for call in mock_graph.query.call_args_list)
        assert "chat_source_link_unique" in executed
        assert "chat_chunk_id_unique" in executed
        assert "chat_tag_name_unique" in executed
        assert "chat_chunk_embedding_idx" in executed
        assert "chat_chunk_text_idx" in executed
        assert "chat_tag_text_idx" in executed

    def test_load_chunk_records_success(self):
        fake_json = '[{"link": "https://x", "tags": ["a"], "chunk": "c"}, 123, {"link": "https://y"}]'

        with (
            patch.object(Path, "open", mock_open(read_data=fake_json)),
            patch(
                "json.load",
                return_value=[
                    {"link": "https://x", "tags": ["a"], "chunk": "c"},
                    123,
                    {"link": "https://y"},
                ],
            ),
        ):
            rows = ingest_chatbot.load_chunk_records(Path("dummy.json"))

        assert rows == [
            {"link": "https://x", "tags": ["a"], "chunk": "c"},
            {"link": "https://y"},
        ]

    def test_load_chunk_records_invalid_payload_raises(self):
        with (
            patch.object(Path, "open", mock_open(read_data="{}")),
            patch("json.load", return_value={"not": "list"}),
        ):
            with pytest.raises(ValueError):
                ingest_chatbot.load_chunk_records(Path("dummy.json"))

    def test_run_script_main_success_and_missing_file(self):
        script_path = os.path.join(TOOLS_DIR, "ingest_to_neo4j_chatbot.py")

        valid_rows = [
            {
                "link": f"https://example.com/{i}",
                "tags": ["AI", "Fasilkom"],
                "chunk": f"chunk-{i}",
            }
            for i in range(100)
        ]
        payload = [*valid_rows, {"link": "", "tags": [], "chunk": "invalid"}]

        with (
            patch.object(Path, "exists", return_value=True),
            patch.object(Path, "open", mock_open(read_data="[]")),
            patch("json.load", return_value=payload),
            patch("builtins.print"),
            patch.object(
                sys.modules["langchain_huggingface"].HuggingFaceEmbeddings.return_value,
                "embed_query",
                return_value=[0.1, 0.2],
            ) as mock_embed,
            patch.object(
                sys.modules["langchain_community.graphs"].Neo4jGraph.return_value,
                "query",
            ) as mock_query,
        ):
            runpy.run_path(script_path, run_name="__main__")

        # 6 index queries + 100 successful ingest rows
        assert mock_query.call_count == 106
        assert mock_embed.call_count == 100

        with patch.object(Path, "exists", return_value=False):
            with pytest.raises(FileNotFoundError):
                runpy.run_path(script_path, run_name="__main__")
