# ruff: noqa: E501

import pytest
from pydantic import ValidationError

from core.schemas.search import (
    AdvancedSearchRequest,
    AdvancedSearchResponse,
    RelatedPage,
)


class TestSearchSchema:
    def test_advanced_search_request_labels_explicit_none(self):
        payload = AdvancedSearchRequest(query="fasilkom", labels=None)
        assert payload.labels is None

    def test_advanced_search_request_source_explicit_none(self):
        payload = AdvancedSearchRequest(query="fasilkom", source=None)
        assert payload.source is None

    def test_advanced_search_request_defaults(self):
        payload = AdvancedSearchRequest(query="fasilkom")

        assert payload.query == "fasilkom"
        assert payload.top_k == 5
        assert payload.include_without_tautan is False

        # new filter defaults
        assert payload.labels is None
        assert payload.matched_by is None
        assert payload.min_score is None
        assert payload.has_tautan is None
        assert payload.jenjang is None
        assert payload.source is None

    def test_advanced_search_request_labels_valid(self):
        payload = AdvancedSearchRequest(
            query="fasilkom", labels=["Beasiswa", "Akademik"]
        )
        assert payload.labels == ["Beasiswa", "Akademik"]

    def test_advanced_search_request_matched_by_valid(self):
        for value in ("vector", "keyword", "hybrid"):
            payload = AdvancedSearchRequest(query="fasilkom", matched_by=value)
            assert payload.matched_by == value

    def test_advanced_search_request_min_score_valid(self):
        payload = AdvancedSearchRequest(query="fasilkom", min_score=0.5)
        assert payload.min_score == pytest.approx(0.5)

        # boundary values
        payload_zero = AdvancedSearchRequest(query="fasilkom", min_score=0.0)
        assert payload_zero.min_score == pytest.approx(0.0)

        payload_one = AdvancedSearchRequest(query="fasilkom", min_score=1.0)
        assert payload_one.min_score == pytest.approx(1.0)

    def test_advanced_search_request_has_tautan_valid(self):
        for value in (True, False):
            payload = AdvancedSearchRequest(query="fasilkom", has_tautan=value)
            assert payload.has_tautan is value

    def test_advanced_search_request_jenjang_valid(self):
        for value in ("S1", "S2", "S3", "sarjana", "magister", "doktor"):
            payload = AdvancedSearchRequest(query="fasilkom", jenjang=value)
            assert payload.jenjang == value

    def test_advanced_search_request_source_valid(self):
        payload = AdvancedSearchRequest(query="fasilkom", source="cs.ui.ac.id")
        assert payload.source == "cs.ui.ac.id"

    def test_advanced_search_request_all_filters_combined(self):
        payload = AdvancedSearchRequest(
            query="beasiswa",
            top_k=10,
            include_without_tautan=True,
            labels=["Beasiswa"],
            matched_by="hybrid",
            min_score=0.7,
            has_tautan=True,
            jenjang="S1",
            source="cs.ui.ac.id",
        )
        assert payload.top_k == 10
        assert payload.labels == ["Beasiswa"]
        assert payload.matched_by == "hybrid"
        assert payload.min_score == pytest.approx(0.7)
        assert payload.has_tautan is True
        assert payload.jenjang == "S1"
        assert payload.source == "cs.ui.ac.id"

    def test_advanced_search_request_query_too_short(self):
        with pytest.raises(ValidationError):
            AdvancedSearchRequest(query="a")

    def test_advanced_search_request_top_k_too_low(self):
        with pytest.raises(ValidationError):
            AdvancedSearchRequest(query="valid", top_k=0)

    def test_advanced_search_request_top_k_too_high(self):
        with pytest.raises(ValidationError):
            AdvancedSearchRequest(query="valid", top_k=21)

    def test_advanced_search_request_matched_by_invalid(self):
        """matched_by harus salah satu dari: vector | keyword | hybrid"""
        with pytest.raises(ValidationError):
            AdvancedSearchRequest(query="fasilkom", matched_by="fuzzy")

    def test_advanced_search_request_min_score_below_zero(self):
        with pytest.raises(ValidationError):
            AdvancedSearchRequest(query="fasilkom", min_score=-0.1)

    def test_advanced_search_request_min_score_above_one(self):
        with pytest.raises(ValidationError):
            AdvancedSearchRequest(query="fasilkom", min_score=1.1)

    def test_advanced_search_request_labels_empty_list_becomes_none(self):
        payload = AdvancedSearchRequest(query="fasilkom", labels=[])
        assert payload.labels is None

    def test_advanced_search_request_jenjang_invalid(self):
        with pytest.raises(ValidationError):
            AdvancedSearchRequest(query="fasilkom", jenjang="S4")

    def test_advanced_search_request_source_empty_string_becomes_none(self):
        payload = AdvancedSearchRequest(query="fasilkom", source="")
        assert payload.source is None

    def test_related_page_valid(self):
        page = RelatedPage(
            title="Beasiswa",
            tautan="https://example.com",
            score=0.9,
            labels=["Beasiswa"],
            snippet="informasi beasiswa",
            matched_by="vector",
        )
        assert page.title == "Beasiswa"
        assert page.score == pytest.approx(0.9)
        assert page.matched_by == "vector"

    def test_related_page_score_boundary(self):
        """score harus dalam rentang [0, 1]"""
        with pytest.raises(ValidationError):
            RelatedPage(
                title="X",
                tautan="https://example.com",
                score=1.5,
                labels=[],
                snippet="s",
                matched_by="vector",
            )

        with pytest.raises(ValidationError):
            RelatedPage(
                title="X",
                tautan="https://example.com",
                score=-0.1,
                labels=[],
                snippet="s",
                matched_by="vector",
            )

    def test_related_page_matched_by_invalid(self):
        with pytest.raises(ValidationError):
            RelatedPage(
                title="X",
                tautan="https://example.com",
                score=0.8,
                labels=[],
                snippet="s",
                matched_by="unknown",
            )

    def test_response_model(self):
        result = AdvancedSearchResponse(
            query="beasiswa",
            total=1,
            raw_total=10,
            results=[
                RelatedPage(
                    title="Beasiswa",
                    tautan="https://example.com",
                    score=0.9,
                    labels=["Beasiswa"],
                    snippet="informasi beasiswa",
                    matched_by="vector",
                )
            ],
        )

        assert result.total == 1
        assert result.raw_total == 10
        assert result.results[0].title == "Beasiswa"

    def test_response_model_empty_results(self):
        result = AdvancedSearchResponse(query="xyz", total=0, raw_total=0, results=[])
        assert result.total == 0
        assert result.raw_total == 0
        assert result.results == []

    def test_response_total_mismatch_raises(self):
        """total harus konsisten dengan jumlah results (jika divalidasi)"""
        with pytest.raises(ValidationError):
            AdvancedSearchResponse(
                query="beasiswa",
                total=5,  # tidak sesuai dengan jumlah results di bawah
                raw_total=5,
                results=[
                    RelatedPage(
                        title="Beasiswa",
                        tautan="https://example.com",
                        score=0.9,
                        labels=["Beasiswa"],
                        snippet="informasi beasiswa",
                        matched_by="vector",
                    )
                ],
            )

    def test_advanced_search_request_pagination_defaults(self):
        payload = AdvancedSearchRequest(query="fasilkom")

        assert payload.page == 1
        assert payload.limit == 10

    def test_advanced_search_request_pagination_valid(self):
        payload = AdvancedSearchRequest(query="fasilkom", page=3, limit=50)

        assert payload.page == 3
        assert payload.limit == 50

    def test_advanced_search_request_page_boundary_valid(self):
        payload = AdvancedSearchRequest(query="fasilkom", page=1)
        assert payload.page == 1

    def test_advanced_search_request_limit_boundary_valid(self):
        payload_min = AdvancedSearchRequest(query="fasilkom", limit=1)
        assert payload_min.limit == 1

        payload_max = AdvancedSearchRequest(query="fasilkom", limit=100)
        assert payload_max.limit == 100

    def test_advanced_search_request_page_zero_raises(self):
        """page=0 harus ValidationError karena ge=1"""
        with pytest.raises(ValidationError):
            AdvancedSearchRequest(query="fasilkom", page=0)

    def test_advanced_search_request_page_negative_raises(self):
        """page negatif harus ValidationError"""
        with pytest.raises(ValidationError):
            AdvancedSearchRequest(query="fasilkom", page=-1)

    def test_advanced_search_request_limit_zero_raises(self):
        """limit=0 harus ValidationError karena ge=1"""
        with pytest.raises(ValidationError):
            AdvancedSearchRequest(query="fasilkom", limit=0)

    def test_advanced_search_request_limit_exceeds_max_raises(self):
        """limit>100 harus ValidationError karena le=100"""
        with pytest.raises(ValidationError):
            AdvancedSearchRequest(query="fasilkom", limit=101)

    def test_advanced_search_request_pagination_combined_with_filters(self):
        payload = AdvancedSearchRequest(
            query="beasiswa",
            page=2,
            limit=25,
            labels=["Beasiswa"],
            matched_by="hybrid",
        )

        assert payload.page == 2
        assert payload.limit == 25
        assert payload.labels == ["Beasiswa"]
