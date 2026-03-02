from pydantic import BaseModel, Field


class AdvancedSearchRequest(BaseModel):
    query: str = Field(..., min_length=2)
    top_k: int = Field(default=5, ge=1, le=20)
    include_without_tautan: bool = False


class RegularSearchRequest(BaseModel):
    query: str = Field(..., min_length=2)
    top_k: int = Field(default=5, ge=1, le=20)
    include_without_tautan: bool = False


class RelatedPage(BaseModel):
    title: str
    tautan: str | None = None
    score: float
    labels: list[str]
    snippet: str
    matched_by: str


class AdvancedSearchResponse(BaseModel):
    query: str
    total: int
    results: list[RelatedPage]


class RegularSearchResponse(BaseModel):
    query: str
    total: int
    results: list[RelatedPage]
