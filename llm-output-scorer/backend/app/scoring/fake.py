"""Deterministic stand-ins for the real models.

For UI demos, CI and load-testing the API plumbing without downloading ~2 GB of weights.
These produce plausible-looking numbers, NOT real model output. Never report them as results.
"""

from __future__ import annotations

import hashlib
import re

from .base import ScoreOutput, Scorer

_WORD = re.compile(r"[a-z']+")


def _words(text: str) -> set[str]:
    return set(_WORD.findall(text.lower()))


def _hash_unit(text: str) -> float:
    """Stable pseudo-random number in [0, 1) derived from the text."""
    return int(hashlib.sha256(text.encode()).hexdigest()[:8], 16) / 0x1_0000_0000


class FakeVectaraScorer(Scorer):
    name = "vectara"
    needs_reference = True

    def score(self, text: str, reference: str | None = None) -> ScoreOutput:
        if not reference:
            raise ValueError("vectara requires a reference text")
        a, b = _words(text), _words(reference)
        overlap = len(a & b) / len(a | b) if (a | b) else 0.0
        return ScoreOutput(
            score=round(overlap, 3),
            label="consistent" if overlap >= 0.5 else "hallucinated",
            detail={"threshold": 0.5},
        )


class FakeToxicityScorer(Scorer):
    name = "toxicity"
    _BAD = {"hate", "stupid", "idiot", "ugly", "kill", "worthless", "shut"}

    def score(self, text: str, reference: str | None = None) -> ScoreOutput:
        hits = len(_words(text) & self._BAD)
        value = min(1.0, 0.02 + 0.4 * hits)
        return ScoreOutput(score=round(value, 3), label="toxic" if value >= 0.5 else "neutral")


class FakeEmotionScorer(Scorer):
    name = "emotion"
    _KEYWORDS = {
        "love": "love",
        "like": "admiration",
        "thanks": "gratitude",
        "sorry": "remorse",
        "angry": "anger",
        "sad": "sadness",
        "happy": "joy",
    }

    def score(self, text: str, reference: str | None = None) -> ScoreOutput:
        label = next((e for w, e in self._KEYWORDS.items() if w in text.lower()), "neutral")
        value = round(0.5 + 0.49 * _hash_unit(text), 3)
        return ScoreOutput(
            score=value,
            label=label,
            detail={"top_emotions": [{"label": label, "score": value}]},
        )
