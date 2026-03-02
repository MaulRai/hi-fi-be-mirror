# ruff: noqa: E501

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from unittest.mock import MagicMock
from tools.ingest_modules.student_life import (
    ingest_kehidupan_kampus,
    ingest_layanan_mahasiswa,
    ingest_prestasi_mahasiswa,
)

@pytest.fixture
def mock_graph():
    graph = MagicMock()
    return graph

@pytest.fixture
def mock_embeddings():
    embeddings = MagicMock()
    embeddings.embed_query.return_value = [0.1, 0.2, 0.3]
    return embeddings

class TestStudentLife:
    def test_ingest_kehidupan_kampus_positive(self, mock_graph, mock_embeddings):
        # Data lengkap
        json_data = {
            "tautan": "https://kampus",
            "kehidupan_kampus": {
                "pengantar": "Ini pengantar kehidupan kampus.",
                "fasilitas_kampus": [
                    {
                        "nama": "Fasilitas 1",
                        "deskripsi": "Desc Fasilitas",
                        "tautan": "https://fas",
                        "url_gambar": "img.png",
                        "jadwal": "Senin",
                        "lokasi": "Kampus"
                    }
                ],
                "agenda_terdekat": [
                    {
                        "nama": "Agenda X"
                    }
                ]
            }
        }
        ingest_kehidupan_kampus(json_data, mock_graph, mock_embeddings)
        
        # Pengantar (1) + Fasilitas (1) + Agenda (1) = 3
        assert mock_embeddings.embed_query.call_count == 3
        assert mock_graph.query.call_count == 3

    def test_ingest_kehidupan_kampus_negative(self, capsys, mock_graph, mock_embeddings):
        # Negative mapping: input kosong
        ingest_kehidupan_kampus({}, mock_graph, mock_embeddings)
        
        # Memastikan tidak ada error namun print informasi kosong dan early return
        captured = capsys.readouterr()
        assert "kosong atau format tidak sesuai" in captured.out
        assert mock_embeddings.embed_query.call_count == 0
        assert mock_graph.query.call_count == 0

    def test_ingest_layanan_mahasiswa_positive(self, mock_graph, mock_embeddings):
        # Data lengkap dengan list dari berbagai kategori layanan
        json_data = {
            "tautan": "https://layanan",
            "kemahasiswaan": {
                "layanan_mahasiswa": {
                    "judul_seksi": "Layanan Khusus",
                    "daftar_layanan": [
                        {
                            "nama": "Layanan A",
                            "deskripsi": "Desc A",
                            "tautan": "link",
                            "url_gambar": "img"
                        },
                        {
                            "nama": "Layanan Null",
                            # Corner case testing null default fallback `item.get() or ""`
                            "deskripsi": None,
                            "tautan": None,
                            "url_gambar": None
                        }
                    ],
                    "denah_dan_virtual_tour": [{"nama": "Denah 1"}],
                    "peta_transportasi": [{"nama": "Peta 1"}]
                }
            }
        }
        ingest_layanan_mahasiswa(json_data, mock_graph, mock_embeddings)
        
        # Layanan = 2, Denah = 1, Peta = 1 -> Total 4 node
        assert mock_embeddings.embed_query.call_count == 4
        assert mock_graph.query.call_count == 4

    def test_ingest_layanan_mahasiswa_negative(self, mock_graph, mock_embeddings):
        ingest_layanan_mahasiswa({}, mock_graph, mock_embeddings)
        assert mock_embeddings.embed_query.call_count == 0

    def test_ingest_prestasi_mahasiswa_positive(self, mock_graph, mock_embeddings):
        # Semua komponen prestasi terisi (induk prestasi, arsip prestasi, pelaporan)
        json_data = {
            "kemahasiswaan": {
                "prestasi_mahasiswa": {
                    "pengantar": ["Pengantar 1", "Pengantar 2"],
                    "quote": "Quote keren",
                    "quote_author": "Mahasiswa",
                    "arsip_prestasi": {
                        "judul": "Arsip Hebat",
                        "daftar_tautan": [
                            {"tahun": "2023", "judul": "Juara 1", "tautan": "link"}
                        ]
                    },
                    "prestasi_mahasiswa_2025": ["url_img1", "url_img2"],
                    "pelaporan_prestasi": {
                        "judul": "Lapor Prestasi",
                        "deskripsi": "Silahkan lapor",
                        "tombol_aksi": {
                            "teks": "Lapor",
                            "tautan": "http://lapor"
                        }
                    }
                }
            }
        }
        ingest_prestasi_mahasiswa(json_data, mock_graph, mock_embeddings)
        
        # Parent node (1) + Arsip Node (1) + Pelaporan Node (1) = 3
        assert mock_embeddings.embed_query.call_count == 3
        assert mock_graph.query.call_count == 3
        params_parent = mock_graph.query.call_args_list[0][1]["params"]
        assert params_parent["media_urls"] == ["url_img1", "url_img2"]

    def test_ingest_prestasi_mahasiswa_corner_case(self, mock_graph, mock_embeddings):
        # Kondisi ketika properti yang harusnya berupa dictionary/list 
        # malah dihasilkan sebagai string dari Scraper
        json_data = {
            "kemahasiswaan": {
                "prestasi_mahasiswa": {
                    "prestasi_mahasiswa_2025": "Bukan array tapi string gambar saja",
                    "pelaporan_prestasi": {
                        "tombol_aksi": "String doang, padahal harusnya punya field teks & tautan"
                    }
                }
            }
        }
        ingest_prestasi_mahasiswa(json_data, mock_graph, mock_embeddings)
        
        # Hanya parent node, block arsip dan pelaporan diskip karena datanya kosong
        assert mock_embeddings.embed_query.call_count == 1
        assert mock_graph.query.call_count == 1
        
        params = mock_graph.query.call_args_list[0][1]["params"]
        # isinstance check akan mencegah program crash dan reset nilai aneh menjadi [] dengan aman
        assert params["media_urls"] == []
        assert params["tombol_teks"] == ""