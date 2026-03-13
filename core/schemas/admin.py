from datetime import datetime, timedelta
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class ToggleRequest(BaseModel):
    enabled: bool


class ToggleStatusResponse(BaseModel):
    enabled: bool
    toggled_at: datetime


LogStatus = Literal["success", "error", "disabled"]


class LogEntry(BaseModel):
    timestamp: datetime
    session_id: str
    client_ip: str
    query: str = Field(..., min_length=1)
    status: LogStatus
    response_time_ms: float = Field(..., ge=0.0)


ExportFormat = Literal["csv", "json"]

_MAX_EXPORT_RANGE_DAYS = 90


class LogExportRequest(BaseModel):
    start_date: datetime
    end_date: datetime
    format: ExportFormat

    @model_validator(mode="after")
    def validate_date_range(self) -> "LogExportRequest":
        if self.end_date < self.start_date:
            raise ValueError("end_date tidak boleh sebelum start_date")
        if (self.end_date - self.start_date) > timedelta(days=_MAX_EXPORT_RANGE_DAYS):
            raise ValueError(f"Rentang export maksimal {_MAX_EXPORT_RANGE_DAYS} hari")
        return self


class LogExportResponse(BaseModel):
    filename: str
    content: str
    total_records: int = Field(..., ge=0)


class LogListResponse(BaseModel):
    logs: list[LogEntry]
    total: int = Field(..., ge=0)
    page: int = Field(..., ge=1)
    limit: int = Field(..., ge=1, le=100)
