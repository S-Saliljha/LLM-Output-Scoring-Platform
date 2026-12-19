"""Runs every enabled scorer on a piece of text, isolating failures."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Literal

from ..metrics import SCORER_LATENCY, SCORER_OUTCOMES
from .base import Scorer

logger = logging.getLogger(__name__)

Status = Literal["ok", "skipped", "error"]


@dataclass
class ScorerResult:
    status: Status
    score: float | None = None
    label: str | None = None
    detail: dict[str, Any] = field(default_factory=dict)
    latency_ms: float = 0.0
    error: str | None = None


class ScoringService:
    def __init__(self, scorers: list[Scorer]) -> None:
        self.scorers = scorers

    def load_all(self) -> None:
        for scorer in self.scorers:
            started = time.perf_counter()
            scorer.load()
            logger.info("loaded scorer=%s in %.1fs", scorer.name, time.perf_counter() - started)

    def analyze(self, text: str, reference: str | None = None) -> dict[str, ScorerResult]:
        """Score `text` with every scorer. One scorer failing never fails the request.

        A failed or inapplicable scorer is reported as status "error" / "skipped" with a
        null score. It is never replaced by a default number, because a plausible-looking
        0.0 would be indistinguishable from a real result.
        """
        results: dict[str, ScorerResult] = {}
        for scorer in self.scorers:
            results[scorer.name] = self._run_one(scorer, text, reference)
        return results

    def _run_one(self, scorer: Scorer, text: str, reference: str | None) -> ScorerResult:
        if scorer.needs_reference and not reference:
            result = ScorerResult(status="skipped", error="requires a 'reference' text")
            SCORER_OUTCOMES.labels(scorer.name, "skipped").inc()
            return result

        started = time.perf_counter()
        try:
            output = scorer.score(text, reference)
            if not 0.0 <= output.score <= 1.0:
                raise ValueError(f"score {output.score} outside [0, 1]")
            result = ScorerResult(
                status="ok", score=output.score, label=output.label, detail=output.detail
            )
        except Exception as exc:  # noqa: BLE001 - isolation boundary, logged below
            logger.exception("scorer=%s failed", scorer.name)
            result = ScorerResult(status="error", error=f"{type(exc).__name__}: {exc}"[:300])

        elapsed = time.perf_counter() - started
        result.latency_ms = round(elapsed * 1000, 2)
        SCORER_LATENCY.labels(scorer.name).observe(elapsed)
        SCORER_OUTCOMES.labels(scorer.name, result.status).inc()
        return result
