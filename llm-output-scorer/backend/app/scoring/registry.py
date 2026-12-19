"""Maps scorer names from configuration to implementations."""

from __future__ import annotations

from .base import Scorer
from .fake import FakeEmotionScorer, FakeToxicityScorer, FakeVectaraScorer
from .hf import EmotionScorer, ToxicityScorer, VectaraScorer

AVAILABLE: dict[str, dict[str, type[Scorer]]] = {
    "hf": {"vectara": VectaraScorer, "toxicity": ToxicityScorer, "emotion": EmotionScorer},
    "fake": {
        "vectara": FakeVectaraScorer,
        "toxicity": FakeToxicityScorer,
        "emotion": FakeEmotionScorer,
    },
}


def build_scorers(names: list[str], backend: str) -> list[Scorer]:
    """Instantiate (but do not load) the requested scorers. Unknown names fail fast."""
    catalogue = AVAILABLE[backend]
    unknown = [n for n in names if n not in catalogue]
    if unknown:
        raise ValueError(f"unknown scorer(s) {unknown}; available: {sorted(catalogue)}")
    if not names:
        raise ValueError("no scorers enabled; set ENABLED_SCORERS")
    if len(set(names)) != len(names):
        raise ValueError(f"duplicate scorer names in {names}")
    return [catalogue[name]() for name in names]
