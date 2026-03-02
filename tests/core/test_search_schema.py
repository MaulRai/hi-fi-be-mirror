# ruff: noqa: E501

import pytest
from pydantic import ValidationError

from core.schemas.search import AdvancedSearchRequest, AdvancedSearchResponse, RelatedPage


class TestSearchSchema:
    def test_advanced_search_request_defaults(self):
        payload = AdvancedSearchRequest(query="fasilkom")

        assert payload.query == "fasilkom"
        assert payload.top_k == 5
        assert payload.include_without_tautan is False

    def test_advanced_search_request_validation(self):
        with pytest.raises(ValidationError):
            AdvancedSearchRequest(query="a")

        with pytest.raises(ValidationError):
            AdvancedSearchRequest(query="valid", top_k=0)

        with pytest.raises(ValidationError):
            AdvancedSearchRequest(query="valid", top_k=21)

    def test_response_model(self):
        result = AdvancedSearchResponse(
            query="beasiswa",
            total=1,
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
        assert result.results[0].title == "Beasiswa"
