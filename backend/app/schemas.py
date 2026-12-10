"""Typed request / response schemas (Pydantic v2). See docs/API.md."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

RiskLevel = Literal["low", "medium", "high"]
Verdict = Literal["phishing", "legitimate"]
Severity = Literal["low", "medium", "high"]


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[dict] | dict | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody


class AnalyzeRequest(BaseModel):
    text: str = Field(..., min_length=1, description="Message text to analyse")
    save_to_history: bool = Field(True, description="Store the result in history")
    store_text: bool = Field(
        False, description="Also store the original text (off by default for privacy)"
    )

    @field_validator("text")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Текст сообщения не может быть пустым")
        return value


class TextSpan(BaseModel):
    start: int
    end: int
    text: str | None = None


class Indicator(BaseModel):
    id: str
    category: Literal["url", "content", "style"]
    severity: Severity
    title: str
    description: str
    matches: list[TextSpan]


class ModelFactor(BaseModel):
    feature: str
    label: str
    block: Literal["word", "char", "stat"]
    contribution: float
    spans: list[TextSpan]


class Thresholds(BaseModel):
    low: float
    decision: float
    high: float


class Explanation(BaseModel):
    summary: str
    model_factors_phishing: list[ModelFactor]
    model_factors_legitimate: list[ModelFactor]
    contribution_totals: dict[str, float]


class AnalysisResponse(BaseModel):
    id: int | None
    created_at: datetime
    verdict: Verdict
    is_phishing: bool
    phishing_probability: float = Field(..., ge=0, le=1, description="Calibrated P(phishing)")
    risk_level: RiskLevel
    thresholds: Thresholds
    explanation: Explanation
    indicators: list[Indicator]
    recommendations: list[str]
    analyzed_text: str | None = Field(
        None,
        description="Cleaned text that spans refer to (omitted in stored history "
        "when the text was not saved)",
    )
    language: str
    model_applicable: bool
    warnings: list[str]
    truncated: bool
    model_version: str
    processing_time_ms: float
    text_stored: bool


class HistoryItem(BaseModel):
    id: int
    created_at: datetime
    verdict: Verdict
    risk_level: RiskLevel
    phishing_probability: float
    indicator_ids: list[str]
    message_length: int
    language: str
    model_version: str
    processing_time_ms: float
    text_stored: bool
    preview: str | None

    @field_validator("created_at")
    @classmethod
    def as_utc(cls, value: datetime) -> datetime:
        return value if value.tzinfo else value.replace(tzinfo=UTC)


class HistoryPage(BaseModel):
    items: list[HistoryItem]
    total: int
    page: int
    page_size: int


class DeletedResponse(BaseModel):
    deleted: int


class CountByKey(BaseModel):
    key: str
    count: int


class DailyCount(BaseModel):
    date: str
    total: int
    phishing: int
    legitimate: int


class IndicatorFrequency(BaseModel):
    id: str
    title: str
    count: int


class StatisticsResponse(BaseModel):
    total: int
    phishing: int
    legitimate: int
    by_risk_level: dict[str, int]
    daily: list[DailyCount]
    indicator_frequency: list[IndicatorFrequency]
    average_processing_time_ms: float | None
    note: str = (
        "Статистика пользовательских проверок. Не является оценкой качества модели — "
        "метрики качества см. /api/v1/model/metrics."
    )


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    model_loaded: bool
    model_version: str | None
    model_error: str | None
    database: bool
    version: str


class AppSettings(BaseModel):
    history_enabled: bool = True
    store_text_by_default: bool = False


class BatchItem(BaseModel):
    row: int
    text_preview: str
    verdict: Verdict | None
    phishing_probability: float | None
    risk_level: RiskLevel | None
    indicator_ids: list[str]
    error: str | None = None


class BatchResponse(BaseModel):
    total: int
    analyzed: int
    failed: int
    phishing: int
    items: list[BatchItem]
    model_version: str
    processing_time_ms: float
