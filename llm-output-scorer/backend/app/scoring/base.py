"""Scorer interface.

A scorer turns text (and optionally a reference/source text) into one number in
[0, 1] plus an optional label. Keeping the interface this small is what lets the
API add a model without touching routes, storage or the UI.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ScoreOutput:
    score: float
    label: str | None = None
    detail: dict[str, Any] = field(default_factory=dict)


class Scorer(ABC):
    #: Key used in API responses, the database and metric labels.
    name: str
    #: True if the model compares the text against a source and is meaningless without one.
    needs_reference: bool = False

    def load(self) -> None:
        """Load weights. Called once at startup, never per request."""

    @abstractmethod
    def score(self, text: str, reference: str | None = None) -> ScoreOutput:
        """Return a score in [0, 1]. Raise on failure; never return a fake default."""
