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

from tools.ingest_modules.berita import ingest_berita


@pytest.fixture
def mock_graph():
    graph = MagicMock()
    return graph


@pytest.fixture
def mock_embeddings():
    embeddings = MagicMock()
    embeddings.embed_query.return_value = [0.1, 0.2, 0.3]
    return embeddings


class TestBerita:
    def test_ingest_berita_positive(self, mock_graph, mock_embeddings):
        # Data berita lengkap
        json_data = {
            "berita": {
                "judul": "Berita Fasilkom Juara",
                "author": "Mahasiswa UI",
                "kategori": "Prestasi",
                "tautan": "https://fasilkom.ui.ac.id/berita-1",
                "tanggal": "12",
                "bulan": "Agustus",
                "gambar": ["img1.png", "img2.jpg"],
                "paragraf_konten": [
                    "Paragraf pertama.",
                    "Paragraf kedua menjuarai lomba.",
                ],
            }
        }
        ingest_berita(json_data, mock_graph, mock_embeddings)

        # Harus memanggil query embedding 1 kali
        assert mock_embeddings.embed_query.call_count == 1
        # Memastikan teks yang digenerate mengandung atribut-atribut yang diekspektasikan
        args, kwargs = mock_embeddings.embed_query.call_args
        full_text = args[0]
        assert "Berita Fasilkom Juara" in full_text
        assert "Prestasi" in full_text
        assert "12 Agustus" in full_text
        assert "img1.png; img2.jpg" in full_text
        assert "https://fasilkom.ui.ac.id/berita-1" in full_text

        # Harus mengeksekusi cypher 1 kali
        assert mock_graph.query.call_count == 1
        args, kwargs = mock_graph.query.call_args
        params = kwargs.get("params", {})
        assert params["judul"] == "Berita Fasilkom Juara"
        assert params["author"] == "Mahasiswa UI"

    def test_ingest_berita_negative(self, mock_graph, mock_embeddings):
        # Negative mapping: input kosong
        json_data = {}
        # Menjalankan fungsi dengan dictionary kosong tidak boleh crash dan mengisi nilai dummy
        ingest_berita(json_data, mock_graph, mock_embeddings)

        assert mock_embeddings.embed_query.call_count == 1
        args, kwargs = mock_embeddings.embed_query.call_args
        full_text = args[0]
        assert "Judul: \nKategori: Uncategorized" in full_text

        assert mock_graph.query.call_count == 1
        args, kwargs = mock_graph.query.call_args
        params = kwargs.get("params", {})
        assert params["judul"] == ""
        assert params["author"] == "Unknown"

    def test_ingest_berita_corner_case_gambar_not_list(
        self, mock_graph, mock_embeddings
    ):
        # Corner case: tipe data pada key 'gambar' ternyata berupa string (bukan array/list)
        # gambar_list akan dianggap string kosong/array kosong
        json_data = {
            "berita": {
                "judul": "Berita Aneh",
                "gambar": "string_gambar_tunggal.png",
                "paragraf_konten": ["Halo dunia"],
            }
        }
        ingest_berita(json_data, mock_graph, mock_embeddings)

        assert mock_embeddings.embed_query.call_count == 1
        args, kwargs = mock_embeddings.embed_query.call_args
        full_text = args[0]
        # Tidak ada output gambar yang digabungkan karena default handling
        assert "Gambar:" not in full_text

        assert mock_graph.query.call_count == 1
        args, kwargs = mock_graph.query.call_args
        params = kwargs.get("params", {})
        assert params["gambar"] == []
