from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class AdvancedSearchRequest(BaseModel):
    query: str = Field(..., min_length=2)
    top_k: int = Field(default=5, ge=1, le=20)
    include_without_tautan: bool = False

    labels: list[str] | None = Field(default=None)
    matched_by: Literal["vector", "keyword", "hybrid"] | None = None
    min_score: float | None = Field(default=None, ge=0.0, le=1.0)
    has_tautan: bool | None = None
    jenjang: Literal["S1", "S2", "S3"] | None = None
    source: str | None = Field(default=None, min_length=1)

    @field_validator("labels")
    @classmethod
    def labels_not_empty(cls, v: list[str] | None) -> list[str] | None:
        if v is not None and len(v) == 0:
            raise ValueError("labels tidak boleh list kosong; gunakan None untuk menonaktifkan filter")
        return v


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
    results: list[RelatedPage]

    @model_validator(mode="after")
    def total_matches_results(self) -> "AdvancedSearchResponse":
        if self.total != len(self.results):
            raise ValueError(
                f"total ({self.total}) tidak konsisten dengan jumlah results ({len(self.results)})"
            )
        return self