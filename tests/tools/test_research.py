<<<<<<< HEAD
=======
# ruff: noqa: E501

import sys
>>>>>>> 11c153935b9f1c29d2327c89d6da981c5d6a1df1
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from unittest.mock import MagicMock

import pytest

from tools.ingest_modules.research import ingest_pakar, ingest_penelitian


@pytest.fixture
def mock_graph():
    graph = MagicMock()
    return graph


@pytest.fixture
def mock_embeddings():
    embeddings = MagicMock()
    embeddings.embed_query.return_value = [0.1, 0.2, 0.3]
    return embeddings


class TestResearch:
    def test_ingest_penelitian_positive(self, mock_graph, mock_embeddings):
        # Data penelitian lengkap
        json_data = {
            "tautan": "https://fasilkom.ui.ac.id/research",
            "penelitian_fasilkom": {
                "pengantar": {
                    "judul": "Penelitian Hebat",
                    "deskripsi": "Deskripsi penelitian",
                },
                "laboratorium_penelitian": [
                    {
                        "nama": "Lab AI",
                        "kepala_lab": "Prof. Budi",
                        "deskripsi": "Lab khusus AI",
                        "url_gambar": "img.png",
                        "topik_penelitian": ["Machine Learning", "NLP"],
                        "tautan_website": "https://ai.lab",
                        "tautan_profil_kepala": "https://profil.budi",
                    },
                    {
                        "nama": "Lab Sistem",
                        "kepala_pusat": "Prof. Andi",
                        "deskripsi": "Sistem Terdistribusi",
                        "topik_penelitian": "String Topic",  # Corner case for topics
                    },
                ],
                "agenda_penelitian": [
                    {
                        "judul_event": "Seminar AI",
                        "tanggal": "15",
                        "bulan": "November",
                        "waktu": "10:00",
                        "lokasi": "Aula Utama",
                    }
                ],
            },
        }
        ingest_penelitian(json_data, mock_graph, mock_embeddings)

        # Pengantar (1) + Lab (2) + Agenda (1) = 4
        assert mock_embeddings.embed_query.call_count == 4
        assert mock_graph.query.call_count == 4

        # Verify parent judul
        assert (
            mock_graph.query.call_args_list[0][1]["params"]["judul"]
            == "Penelitian Hebat"
        )

    def test_ingest_penelitian_negative(self, mock_graph, mock_embeddings):
        # Data kosong
        json_data = {}
        ingest_penelitian(json_data, mock_graph, mock_embeddings)

        # Hanya insert node pengantar (default_values)
        assert mock_embeddings.embed_query.call_count == 1
        assert mock_graph.query.call_count == 1

        params = mock_graph.query.call_args_list[0][1]["params"]
        assert params["judul"] == "Penelitian Fasilkom UI"
        assert params["deskripsi"] == ""

    def test_ingest_pakar_positive(self, mock_graph, mock_embeddings):
        json_data = {
            "pakar_fasilkom": {
                "tautan": "https://pakar",
                "judul": "Direktori Pakar",
                "deskripsi": "Kumpulan Pakar",
                "subjudul": "Subjudul list",
                "daftar_kepakaran": [
                    {"bidang": "Kecerdasan Buatan", "tautan": "https://pakar/ai"}
                ],
            }
        }
        ingest_pakar(json_data, mock_graph, mock_embeddings)

        # PakarDir (1) + Kepakaran (1) = 2
        assert mock_embeddings.embed_query.call_count == 2
        assert mock_graph.query.call_count == 2

        assert (
            mock_graph.query.call_args_list[0][1]["params"]["judul"]
            == "Direktori Pakar"
        )

    def test_ingest_pakar_negative(self, mock_graph, mock_embeddings):
        json_data = {}
        ingest_pakar(json_data, mock_graph, mock_embeddings)

        # Hanya Pakar Directory default
        assert mock_embeddings.embed_query.call_count == 1
        assert mock_graph.query.call_count == 1

        params = mock_graph.query.call_args_list[0][1]["params"]
        assert params["judul"] == "Pakar Fasilkom UI"
        assert params["deskripsi"] == ""
