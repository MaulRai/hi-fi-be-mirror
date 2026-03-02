# ruff: noqa: E501

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from unittest.mock import MagicMock
from tools.ingest_modules.academics import (
    ingest_program_studi,
    ingest_beasiswa,
    ingest_kunjungan_kampus,
    ingest_sarjana,
    ingest_pascasarjana,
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

class TestAcademics:
    
    def test_ingest_program_studi(self, mock_graph, mock_embeddings):
        # Positive case
        json_data = {
            "ik": {
                "program_studi": {
                    "nama": "Ilmu Komputer",
                    "fakultas": "Fasilkom",
                    "deskripsi": "Deskripsi IK"
                },
                "visi_misi": {
                    "visi": "Visi IK"
                },
                "faq": [
                    {"pertanyaan": "Q1", "jawaban": "A1"}
                ]
            }
        }
        ingest_program_studi(json_data, mock_graph, mock_embeddings)
        assert mock_embeddings.embed_query.call_count == 2
        assert mock_graph.query.call_count == 2

        # Negative / Empty case
        mock_graph.reset_mock()
        mock_embeddings.reset_mock()
        ingest_program_studi({}, mock_graph, mock_embeddings, key_utama="invalid")
        assert mock_embeddings.embed_query.call_count == 1
        assert mock_graph.query.call_count == 1

    def test_ingest_beasiswa(self, mock_graph, mock_embeddings):
        json_data = {
            "beasiswa": [
                {"nama": "Beasiswa A", "deskripsi": "Desc A", "tautan": "Link A"},
                {"nama": "Beasiswa B", "deskripsi": "Desc B", "tautan": "Link B"}
            ]
        }
        ingest_beasiswa(json_data, mock_graph, mock_embeddings)
        assert mock_embeddings.embed_query.call_count == 2
        assert mock_graph.query.call_count == 2

        # Empty case
        mock_graph.reset_mock()
        mock_embeddings.reset_mock()
        ingest_beasiswa({}, mock_graph, mock_embeddings)
        assert mock_embeddings.embed_query.call_count == 0
        assert mock_graph.query.call_count == 0

    def test_ingest_kunjungan_kampus(self, mock_graph, mock_embeddings):
        json_data = {
            "kunjungan_kampus": {
                "judul": "Kunjungan 1",
                "deskripsi": "Desc",
                "jadwal_kunjungan": "Jadwal",
                "keterangan_kunjungan": ["Ket 1", "Ket 2"],
                "kontak_dan_lokasi": {
                    "divisi": "Humas",
                    "alamat": "Alamat",
                    "telepon": "123",
                    "email": "email@test.com"
                },
                "frequently_asked_questions": [
                    {"pertanyaan": "Q1", "jawaban": "A1"}
                ]
            }
        }
        ingest_kunjungan_kampus(json_data, mock_graph, mock_embeddings)
        assert mock_embeddings.embed_query.call_count == 2
        assert mock_graph.query.call_count == 2

        # Empty case
        mock_graph.reset_mock()
        mock_embeddings.reset_mock()
        ingest_kunjungan_kampus({}, mock_graph, mock_embeddings)
        assert mock_embeddings.embed_query.call_count == 1
        assert mock_graph.query.call_count == 1

    def test_ingest_sarjana_full(self, mock_graph, mock_embeddings):
        json_data = {
            "ik": {
                "program_studi": {
                    "nama": "Ilmu Komputer",
                    "fakultas": "Fasilkom",
                    "deskripsi": ["Deskripsi 1", "Deskripsi 2"],
                    "akreditasi_program": "Unggul",
                    "total_durasi": "4 tahun",
                },
                "visi_misi": {
                    "visi": "Visi",
                    "misi": ["Misi 1", "Misi 2"]
                },
                "profil_lulusan": {
                    "karakteristik": ["Karakter 1"]
                },
                "capaian_pembelajaran": [
                    {"kode": "CP1", "deskripsi": "Desc CP1"}
                ],
                "kurikulum_semester": [
                    {"semester": "1", "mata_kuliah": ["MK1", {"nama_mata_kuliah": "MK2"}, {"nama": "MK3"}, {"": "MK4"}]}
                ],
                "bidang_minat": ["Minat 1"],
                "peminatan": [{"nama": "Peminatan 1"}, {}],
                "link_peminatan": "link_1",
                "peminatan_dan_lab": {
                    "daftar_lab": [{"nama_lab": "Lab 1"}]
                },
                "prospek_karir": ["Karir 1"],
                "kurikulum": {
                    "keunggulan": ["Unggul 1"],
                    "mata_kuliah_wajib": [
                        {
                            "kelompok": "Wajib 1",
                            "daftar": ["MK Wajib 1", {"nama": "MK Wajib 2", "sks": "3"}]
                        }
                    ],
                    "mata_kuliah_pilihan": ["MK Pilihan 1", {"nama": "MK Pilihan 2"}]
                },
                "penerimaan_mahasiswa": {
                    "jalur_masuk": {
                        "jalur_tes": [{"nama": "Tes 1"}],
                        "jalur_tanpa_tes": [{"nama": "Tanpa Tes 1"}]
                    }
                },
                "mitra_universitas_dan_gelar": [
                    {
                        "universitas": "Uni A",
                        "negara": "Negara A",
                        "skema_transfer": "Skema A",
                        "gelar_partner": "Gelar A"
                    }
                ],
                "persyaratan_masuk": {
                    "Umum": "Syarat Umum",
                    "Spesifik": {
                        "A": "Syarat A"
                    }
                },
                "faq": [
                    {"pertanyaan": "Q1", "jawaban": "A1"}
                ],
                "alumni": ["Alumni 1"]
            }
        }
        ingest_sarjana(json_data, mock_graph, mock_embeddings, key="ik")
        # Cover string link_peminatan changed to list
        # cover akreditasi_program fallback
        # cover list of deskripsi
        # and so on

    def test_ingest_sarjana_str_cases(self, mock_graph, mock_embeddings):
        # Corner cases: link_peminatan is already list, deskripsi is str
        json_data = {
            "program_studi": {
                "akreditasi": "A",
                "lama_studi": "4 Tahun",
                "deskripsi": "Desc"
            },
            "link_peminatan": ["link_1", "link_2"]
        }
        ingest_sarjana(json_data, mock_graph, mock_embeddings, key=None)

    def test_ingest_pascasarjana_full(self, mock_graph, mock_embeddings):
        json_data = {
            "mti": {
                "program_studi": {
                    "nama": "MTI",
                    "deskripsi_umum": "Desc Umum",
                    "visi_dan_misi": {
                        "misi": ["Misi 1", "Misi 2"]
                    },
                    "lama_studi": {
                        "deskripsi": "Lama",
                        "student_journey": [
                            {"keterangan": "Ket", "tautan": "Ta"}
                        ]
                    },
                    "fasilitas_riset": {
                        "daftar_laboratorium": [{"nama": "Lab A", "tautan": "Ta"}],
                        "pusat_penelitian": [{"nama": "Pusat A", "tautan": "Ta"}]
                    },
                    "semester1": {
                        "daftar_mata_kuliah": [{"kode": "M1", "nama_mata_kuliah": "Nam M1", "sks": "3"}]
                    },
                    "peminatan": [{"nama": "Pem 1", "tautan": "Ta"}],
                    "peminatan_kurikulum_2020": [{"nama_peminatan": "Pem 2"}],
                    "specialization_tracks_kurikulum_2024": [{"nama_track": "Pem 3"}],
                    "mata_kuliah_peminatan": {"peminatan": [{"nama_distribusi": "Pem 4"}]},
                    "kekhususan": {"peminatan": [{}]}, # empty name
                    "tanggal_penting": {
                        "jadwal": [{"kegiatan": "Keg 1"}],
                        "jadwal2": {"kegiatan": "Keg 2"}
                    },
                    "persyaratan_pendaftaran": {
                        "persyaratan": ["Syarat 1", {"keterangan": "Syarat 1 ket"}],
                        "dokumen": [{"": "Syarat 2 doc"}]
                    },
                    "persyaratan_akademik": ["Akad 1", {}],
                    "kriteria_penerimaan": [{}],
                    "persyaratan_administrasi": {
                        "dokumen": ["Admin 1"]
                    },
                    "calon_dosen_pembimbing": {
                        "tautan_daftar_dosen": ["Link dosen 1", ""]
                    }
                },
                "frequently_asked_questions": [
                    {"pertanyaan": "Q1", "jawaban": "A1"}
                ]
            }
        }
        ingest_pascasarjana(json_data, mock_graph, mock_embeddings, key="mti")

    def test_ingest_pascasarjana_str_cases(self, mock_graph, mock_embeddings):
        json_data = {
            "nama": "MTI",
            "lama_studi": "Lama",
            "tanggal_penting": [
                {"gelombang": "Gel 1"}
            ],
            "persyaratan_pendaftaran": ["Syarat array"],
            "calon_dosen_pembimbing": {
                "tautan_daftar_dosen": "Link dosen as str"
            }
        }
        # Data directly represents prodi, key is None
        ingest_pascasarjana(json_data, mock_graph, mock_embeddings, key=None)

    def test_ingest_pascasarjana_tanggal_aneh(self, mock_graph, mock_embeddings):
        # cover when tanggal_penting is str, or other dict
        json_data = {
            "mti": {
                "program_studi": {
                    "lama_studi": None,
                    "tanggal_penting": "Not a dict or list",
                }
            }
        }
        ingest_pascasarjana(json_data, mock_graph, mock_embeddings, key="mti")
