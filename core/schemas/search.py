from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

MatchedByFilter = Literal["vector", "keyword", "hybrid"]
JenjangFilter = Literal["S1", "S2", "S3", "sarjana", "magister", "doktor"]


class AdvancedSearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=10000)
    top_k: int = Field(default=5, ge=1, le=20)
    include_without_tautan: bool = False

    labels: list[str] | None = Field(default=None)
    matched_by: MatchedByFilter | None = None
    min_score: float | None = Field(default=None, ge=0.0, le=1.0)
    has_tautan: bool | None = None
    jenjang: JenjangFilter | None = None
    source: str | None = None
    page: int = Field(default=1, ge=1)
    limit: int = Field(default=10, ge=1, le=100)

    @field_validator("labels")
    @classmethod
    def normalize_labels(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [
            item.strip() for item in value if isinstance(item, str) and item.strip()
        ]
        return cleaned or None

    @field_validator("source")
    @classmethod
    def normalize_source(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class RegularSearchRequest(BaseModel):
    query: str = Field(..., min_length=2)
    top_k: int = Field(default=5, ge=1, le=20)
    include_without_tautan: bool = False


class RelatedPage(BaseModel):
    title: str
    tautan: str | None = None
    score: float = Field(..., ge=0.0, le=1.0)
    labels: list[str]
    snippet: str
    matched_by: Literal["vector", "keyword", "hybrid", "reserved", "keyword+vector"]


class AdvancedSearchResponse(BaseModel):
    query: str
    total: int
    raw_total: int
    results: list[RelatedPage]

    @model_validator(mode="after")
    def total_matches_results(self) -> "AdvancedSearchResponse":
        if self.total != len(self.results):
            raise ValueError(
                f"total ({self.total}) tidak konsisten dengan jumlah results ({len(self.results)})"
            )
        return self


class RegularSearchResponse(BaseModel):
    query: str
    total: int
    raw_total: int
    results: list[RelatedPage]
