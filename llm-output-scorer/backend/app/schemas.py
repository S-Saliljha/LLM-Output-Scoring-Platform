"""Request and response models. These are the API contract (see docs/API.md)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

MAX_TEXT_CHARS = 10_000


class ScoreRequest(BaseModel):
    text: str = Field(
        description="The text to score, e.g. an LLM output.", min_length=1, max_length=MAX_TEXT_CHARS
    )
    reference: str | None = Field(
        default=None,
        max_length=MAX_TEXT_CHARS,
        description="Source text the output should be consistent with. Required by the "
        "'vectara' scorer; without it that scorer is reported as 'skipped'.",
    )

    @field_validator("text")
    @classmethod
    def text_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("text must not be blank")
        return value

    @field_validator("reference")
    @classmethod
    def blank_reference_is_none(cls, value: str | None) -> str | None:
        return value if value and value.strip() else None


class ScorerResultOut(BaseModel):
    status: Literal["ok", "skipped", "error"]
    score: float | None = Field(description="0..1, or null if status is not 'ok'")
    label: str | None = None
    detail: dict[str, Any] = {}
    latency_ms: float
    error: str | None = None


class AnalysisOut(BaseModel):
    id: int
    created_at: datetime
    text: str
    reference: str | None
    results: dict[str, ScorerResultOut]
    total_latency_ms: float


class HistoryOut(BaseModel):
    items: list[AnalysisOut]
    total: int
    limit: int
    offset: int


class ScorerStats(BaseModel):
    ok: int
    skipped: int
    error: int
    mean_score: float | None
    mean_latency_ms: float | None


class StatsOut(BaseModel):
    total_analyses: int
    window: int = Field(description="Number of most recent analyses the per-scorer stats cover")
    scorers: dict[str, ScorerStats]


class HealthOut(BaseModel):
    status: Literal["ok", "unavailable"]
    detail: str | None = None
