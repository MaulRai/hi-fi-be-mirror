import unittest
from unittest.mock import patch

from core.services.search_service import SearchService


class TestSearchServiceStartup(unittest.TestCase):
    def setUp(self) -> None:
        # Reset singleton between tests if needed, though we'll mock mostly.
        pass

    @patch("core.services.search_service.get_neo4j_connection")
    @patch("core.services.search_service.HuggingFaceEmbeddings")
    def test_search_service_warmup_success(self, mock_huggingface, mock_neo4j):
        """[POSITIVE] Berhasil melakukan warmup model embedding saat startup."""
        service = SearchService()

        # Method warmup() belum ada di level logic (RED phase)
        # Atau jika ada, kita ingin mengetes dia memanggil _get_embeddings()
        service.warmup()

        # Memastikan instansi HuggingFaceEmbeddings dibuat sekali
        mock_huggingface.assert_called_once()
        self.assertIsNotNone(service._embeddings)

    @patch("core.services.search_service.get_neo4j_connection")
    @patch("core.services.search_service.HuggingFaceEmbeddings")
    def test_singleton_reuse_after_warmup(self, mock_huggingface, mock_neo4j):
        """[NEGATIVE] Memastikan model tidak di-inisialisasi ulang setelah warmup."""
        service = SearchService()
        service.warmup()  # First call

        # Simulasi pemanggilan kedua melalui service lain atau method lain
        service._get_embeddings()

        # Harus tetap dipanggil sekali saja (Singleton reuse)
        mock_huggingface.assert_called_once()

    @patch("core.services.search_service.get_neo4j_connection")
    def test_warmup_error_handling(self, mock_neo4j):
        """[EDGE CASE] Menangani kegagalan inisialisasi model secara aman."""
        service = SearchService()

        # Mocking HuggingFaceEmbeddings agar melempar error
        with patch(
            "core.services.search_service.HuggingFaceEmbeddings",
            side_effect=Exception("Model path not found"),
        ):
            # Warmup harus menangkap error dan tidak membuat server crash total
            # (Misal: log warning dan biarkan logic fallback jalan nanti)
            service.warmup()

            # Embeddings harus tetap None karena gagal
            self.assertIsNone(service._embeddings)
