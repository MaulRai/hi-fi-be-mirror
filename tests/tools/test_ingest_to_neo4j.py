<<<<<<< HEAD
=======
# ruff: noqa: E501

import sys
>>>>>>> 11c153935b9f1c29d2327c89d6da981c5d6a1df1
import os
import sys
from unittest.mock import MagicMock, mock_open, patch

import pytest

# Mock the entire langchain module dependencies to avoid ModuleNotFoundError during test collection
sys.modules["langchain_community"] = MagicMock()
sys.modules["langchain_community.graphs"] = MagicMock()
sys.modules["langchain_community.graphs"].Neo4jGraph = MagicMock()  # type: ignore
sys.modules["langchain_huggingface"] = MagicMock()
sys.modules["langchain_huggingface"].HuggingFaceEmbeddings = MagicMock()  # type: ignore
sys.modules["dotenv"] = MagicMock()

tools_dir = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "tools",
)
sys.path.append(tools_dir)
import tools.ingest_to_neo4j as ingest_main  # noqa: E402


class TestIngestToNeo4j:
    def test_safe_join_wrapper(self):
        # Tes wrapper _safe_join
        assert ingest_main._safe_join(["A", "B"]) == "A; B"
        assert ingest_main._safe_join([]) == ""

    @patch("tools.ingest_to_neo4j._ingest_berita")
    def test_ingest_berita_wrapper(self, mock_func):
        data = {"berita": {}}
        ingest_main.ingest_berita(data)
        mock_func.assert_called_once_with(
            data, ingest_main.graph, ingest_main.embeddings
        )

    @patch("tools.ingest_to_neo4j._ingest_program_studi")
    def test_ingest_program_studi_wrapper(self, mock_func):
        data = {"ik": {}}
        ingest_main.ingest_program_studi(data, key_utama="ik")
        mock_func.assert_called_once_with(
            data, ingest_main.graph, ingest_main.embeddings, key_utama="ik"
        )

    @patch("tools.ingest_to_neo4j._ingest_agenda_fakultas")
    def test_ingest_agenda_fakultas_wrapper(self, mock_func):
        data = {}
        ingest_main.ingest_agenda_fakultas(data)
        mock_func.assert_called_once_with(
            data, ingest_main.graph, ingest_main.embeddings
        )

    @patch("tools.ingest_to_neo4j._ingest_staff_timeline")
    def test_ingest_staff_timeline_wrapper(self, mock_func):
        data = {}
        ingest_main.ingest_staff_timeline(data)
        mock_func.assert_called_once_with(
            data, ingest_main.graph, ingest_main.embeddings
        )

    @patch("tools.ingest_to_neo4j._ingest_beasiswa")
    def test_ingest_beasiswa_wrapper(self, mock_func):
        data = {}
        ingest_main.ingest_beasiswa(data)
        mock_func.assert_called_once_with(
            data, ingest_main.graph, ingest_main.embeddings
        )

    @patch("tools.ingest_to_neo4j._ingest_kunjungan_kampus")
    def test_ingest_kunjungan_kampus_wrapper(self, mock_func):
        data = {}
        ingest_main.ingest_kunjungan_kampus(data)
        mock_func.assert_called_once_with(
            data, ingest_main.graph, ingest_main.embeddings
        )

    @patch("tools.ingest_to_neo4j._ingest_kehidupan_kampus")
    def test_ingest_kehidupan_kampus_wrapper(self, mock_func):
        data = {}
        ingest_main.ingest_kehidupan_kampus(data)
        mock_func.assert_called_once_with(
            data, ingest_main.graph, ingest_main.embeddings
        )

    @patch("tools.ingest_to_neo4j._ingest_layanan_mahasiswa")
    def test_ingest_layanan_mahasiswa_wrapper(self, mock_func):
        data = {}
        ingest_main.ingest_layanan_mahasiswa(data)
        mock_func.assert_called_once_with(
            data, ingest_main.graph, ingest_main.embeddings
        )

    @patch("tools.ingest_to_neo4j._ingest_prestasi_mahasiswa")
    def test_ingest_prestasi_mahasiswa_wrapper(self, mock_func):
        data = {}
        ingest_main.ingest_prestasi_mahasiswa(data)
        mock_func.assert_called_once_with(
            data, ingest_main.graph, ingest_main.embeddings
        )

    @patch("tools.ingest_to_neo4j._ingest_penelitian")
    def test_ingest_penelitian_wrapper(self, mock_func):
        data = {}
        ingest_main.ingest_penelitian(data)
        mock_func.assert_called_once_with(
            data, ingest_main.graph, ingest_main.embeddings
        )

    @patch("tools.ingest_to_neo4j._ingest_pakar")
    def test_ingest_pakar_wrapper(self, mock_func):
        data = {}
        ingest_main.ingest_pakar(data)
        mock_func.assert_called_once_with(
            data, ingest_main.graph, ingest_main.embeddings
        )

    @patch("tools.ingest_to_neo4j._ingest_sarjana")
    def test_ingest_sarjana_wrapper(self, mock_func):
        data = {}
        ingest_main.ingest_sarjana(data, key="ik")
        mock_func.assert_called_once_with(
            data, ingest_main.graph, ingest_main.embeddings, key="ik"
        )

    @patch("tools.ingest_to_neo4j._ingest_pascasarjana")
    def test_ingest_pascasarjana_wrapper(self, mock_func):
        data = {}
        ingest_main.ingest_pascasarjana(data, key="mti")
        mock_func.assert_called_once_with(
            data, ingest_main.graph, ingest_main.embeddings, key="mti"
        )

    def test_run_script_coverage(self):
        import runpy

        with (
            patch("os.path.exists") as mock_exists,
            patch("builtins.open", mock_open(read_data="{}")),
            patch("json.load", return_value={}),
        ):
            # path exists = True
            mock_exists.return_value = True

            with (
                patch("tools.ingest_to_neo4j.ingest_berita"),
                patch("tools.ingest_to_neo4j.ingest_sarjana"),
                patch("tools.ingest_to_neo4j.ingest_beasiswa"),
                patch("tools.ingest_to_neo4j.ingest_agenda_fakultas"),
                patch("tools.ingest_to_neo4j.ingest_staff_timeline"),
                patch("tools.ingest_to_neo4j.ingest_kunjungan_kampus"),
                patch("tools.ingest_to_neo4j.ingest_kehidupan_kampus"),
                patch("tools.ingest_to_neo4j.ingest_layanan_mahasiswa"),
                patch("tools.ingest_to_neo4j.ingest_prestasi_mahasiswa"),
                patch("tools.ingest_to_neo4j.ingest_penelitian"),
                patch("tools.ingest_to_neo4j.ingest_pakar"),
                patch("tools.ingest_to_neo4j.ingest_pascasarjana"),
                patch.object(
                    sys.modules["langchain_community.graphs"].Neo4jGraph.return_value,
                    "query",
                ),
            ):
                runpy.run_path(
                    os.path.join(tools_dir, "ingest_to_neo4j.py"), run_name="__main__"
                )

            # path exists = False memicu raise FileNotFoundError
            mock_exists.return_value = False
            with pytest.raises(FileNotFoundError):
                runpy.run_path(
                    os.path.join(tools_dir, "ingest_to_neo4j.py"), run_name="__main__"
                )
