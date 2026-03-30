import unittest
from unittest.mock import MagicMock, patch

from core.services.search_service import SearchService


class TestSearchServiceSync(unittest.TestCase):
    def setUp(self) -> None:
        # Patch Neo4j connection globally for this test
        self.neo4j_patcher = patch("core.services.search_service.get_neo4j_connection")
        self.mock_neo4j = self.neo4j_patcher.start()

        self.service = SearchService()
        self.service.neo4j_service = MagicMock()
        self.service._embeddings = MagicMock()

    def tearDown(self) -> None:
        self.neo4j_patcher.stop()

    def test_sync_layout_page_success(self):
        """[POSITIVE] Berhasil sinkronisasi layout ke Neo4j."""
        mock_embedding = [0.1, 0.2, 0.3]
        self.service._embeddings.embed_query.return_value = mock_embedding

        self.service.sync_layout_page(slug="test-slug", title="Test Title")

        self.service.neo4j_service.upsert_layout_node.assert_called_once_with(
            slug="test-slug", title="Test Title", embedding=mock_embedding
        )

    @patch("core.services.search_service.logger")
    def test_sync_layout_page_error_handling(self, mock_logger):
        """[NEGATIVE] Menangani error saat sinkronisasi Neo4j secara aman."""
        self.service._embeddings.embed_query.side_effect = Exception("Neo4j Offline")

        # Harusnya tidak melempar Exception ke luar
        self.service.sync_layout_page(slug="error-slug", title="Error Title")

        # Memastikan log warning dipanggil
        mock_logger.warning.assert_called()
