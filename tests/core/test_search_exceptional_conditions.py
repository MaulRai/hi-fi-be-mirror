from unittest.mock import MagicMock, patch

import pytest

from core.services.search_service import SearchService


def test_search_service_embedding_failure_real_class(monkeypatch):
    """[NEGATIVE] Memverifikasi real SearchService tetap jalan (fallback) meski embedding fail."""
    monkeypatch.setattr(
        "core.database.neo4j_connection.get_neo4j_connection", MagicMock()
    )

    # Mock Neo4j Service & results
    fake_neo4j = MagicMock()
    fake_neo4j.keyword_search.return_value = []
    fake_neo4j.keyword_search_chunks.return_value = []

    service = SearchService()
    service.neo4j_service = fake_neo4j

    # Simulasikan failure di HuggingFaceEmbeddings
    fake_embeddings = MagicMock()
    fake_embeddings.embed_query.side_effect = Exception("Model AI mati lampu")
    service._embeddings = fake_embeddings

    # Pakai query panjang agar strategy = VECTOR
    v_res, _ = service._execute_adaptive_retrieval(
        "Bagaimana cara mendaftar kuliah di Fasilkom UI tahun ini?", top_k=5
    )

    # Assertions
    assert v_res == []
    # Karena vector fail, strategy berubah jadi KEYWORD, lalu masuk ke _run_keyword_search
    # Pastikan salah satu keyword search dipanggil
    assert fake_neo4j.keyword_search.called or fake_neo4j.keyword_search_chunks.called


def test_search_service_keyword_fallback_to_vector_real_class(monkeypatch):
    """[POSITIVE] Memverifikasi real SearchService mencoba vector kalau keyword zonk."""
    monkeypatch.setattr(
        "core.database.neo4j_connection.get_neo4j_connection", MagicMock()
    )

    service = SearchService()
    service.neo4j_service = MagicMock()
    service.neo4j_service.keyword_search.return_value = []
    service.neo4j_service.keyword_search_chunks.return_value = []

    # Kita ingin hit jalur fallback ke vector di dalam _run_keyword_search
    with patch.object(service, "_run_vector_search", return_value=[]) as mock_v:
        service._run_keyword_search("query pendek", 10, [], 5, 0.65)
        mock_v.assert_called_once()


def test_rejects_excessively_long_query():
    from pydantic import ValidationError

    from core.schemas.search import AdvancedSearchRequest

    long_query = "a" * 10001
    with pytest.raises(ValidationError):
        AdvancedSearchRequest(query=long_query)


def test_build_strict_query_trash_input():
    """[CORNER] Baris 128: Query tanpa karakter alfanumerik."""
    # Seharusnya melempar query apa adanya jika split() kosong
    res = SearchService._build_strict_query("!!!")
    assert res == "!!!"


def test_warmup_success_coverage(monkeypatch):
    """[POSITIVE] Baris 597-599: Warmup sukses."""
    monkeypatch.setattr(
        "core.database.neo4j_connection.get_neo4j_connection", MagicMock()
    )
    service = SearchService()
    service._embeddings = MagicMock()
    # Panggil warmup
    service.warmup()
    # Berhasil melewati baris 597-599


def test_warmup_error_coverage(monkeypatch):
    """[NEGATIVE] Baris 600-602: Warmup exception."""
    monkeypatch.setattr(
        "core.database.neo4j_connection.get_neo4j_connection", MagicMock()
    )
    service = SearchService()
    # Paksa error saat get_embeddings
    with patch.object(
        service, "_get_embeddings", side_effect=Exception("Crash during startup")
    ):
        service.warmup()
        # Berhasil melewati baris 600-602 (logged as warning)
