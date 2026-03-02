# ruff: noqa: E501

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from unittest.mock import MagicMock
from tools.ingest_modules.agenda import ingest_agenda_fakultas, ingest_staff_timeline

@pytest.fixture
def mock_graph():
    graph = MagicMock()
    return graph

@pytest.fixture
def mock_embeddings():
    embeddings = MagicMock()
    embeddings.embed_query.return_value = [0.1, 0.2, 0.3]
    return embeddings

class TestAgenda:
    def test_ingest_agenda_fakultas_positive(self, mock_graph, mock_embeddings):
        # Data lengkap dengan lokasi
        json_data = {
            "agenda_fakultas": [
                {
                    "judul_event": "Agenda 1",
                    "tanggal": "10",
                    "bulan": "Oktober",
                    "waktu": "08:00",
                    "lokasi": "Aula Utama",
                    "tautan_agenda": "http://link.com",
                    "tautan_gambar": "http://image.com"
                }
            ]
        }
        ingest_agenda_fakultas(json_data, mock_graph, mock_embeddings)
        assert mock_embeddings.embed_query.call_count == 1
        assert mock_graph.query.call_count == 1
        
    def test_ingest_agenda_fakultas_corner_case(self, mock_graph, mock_embeddings):
        # Data tanpa lokasi atau lokasi null/kosong
        json_data = {
            "agenda_fakultas": [
                {
                    "judul_event": "Agenda 2",
                    "lokasi": ""
                },
                {
                    "judul_event": "Agenda 3",
                    "lokasi": None
                }
            ]
        }
        ingest_agenda_fakultas(json_data, mock_graph, mock_embeddings)
        assert mock_embeddings.embed_query.call_count == 2
        assert mock_graph.query.call_count == 2

    def test_ingest_agenda_fakultas_negative(self, mock_graph, mock_embeddings):
        # Key string salah atau dictionary kosong
        json_data = {"salah_key": []}
        ingest_agenda_fakultas(json_data, mock_graph, mock_embeddings)
        assert mock_embeddings.embed_query.call_count == 0
        assert mock_graph.query.call_count == 0

    def test_ingest_staff_timeline_positive(self, mock_graph, mock_embeddings):
        # Data lengkap dengan lokasi
        json_data = {
            "staff-timeline": [
                {
                    "judul_event": "Staff Event 1",
                    "tanggal": "12",
                    "bulan": "November",
                    "waktu": "10:00",
                    "lokasi": "Ruang Rapat",
                    "tautan_staff_timeline": "http://staff.com",
                    "tautan_gambar": "http://image-staff.com"
                }
            ]
        }
        ingest_staff_timeline(json_data, mock_graph, mock_embeddings)
        assert mock_embeddings.embed_query.call_count == 1
        assert mock_graph.query.call_count == 1

    def test_ingest_staff_timeline_corner_case(self, mock_graph, mock_embeddings):
        # Lokasi empty string atau none
        json_data = {
            "staff-timeline": [
                {
                    "judul_event": "Staff Event 2",
                    "lokasi": ""
                },
                {
                    "judul_event": "Staff Event 3",
                    "lokasi": None
                }
            ]
        }
        ingest_staff_timeline(json_data, mock_graph, mock_embeddings)
        assert mock_embeddings.embed_query.call_count == 2
        assert mock_graph.query.call_count == 2

    def test_ingest_staff_timeline_negative(self, mock_graph, mock_embeddings):
        # Key dict missing
        json_data = {}
        ingest_staff_timeline(json_data, mock_graph, mock_embeddings)
        assert mock_embeddings.embed_query.call_count == 0
        assert mock_graph.query.call_count == 0