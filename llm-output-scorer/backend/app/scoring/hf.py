"""Real scorers backed by Hugging Face models.

torch / transformers are imported inside load() so that importing this module,
building the registry and running the unit tests never needs them installed.
"""

from __future__ import annotations

from typing import Any

from .base import ScoreOutput, Scorer

MAX_TOKENS = 512


def normalise_pipeline_output(raw: Any) -> list[dict[str, Any]]:
    """Return a flat list of {"label", "score"} dicts.

    A text-classification pipeline called with top_k=None returns a list of dicts for a
    single string in some transformers versions and a list containing that list in
    others. Accept both so a library upgrade cannot silently break scoring.
    """
    if isinstance(raw, list) and raw and isinstance(raw[0], list):
        raw = raw[0]
    if not isinstance(raw, list) or not raw or not all(isinstance(item, dict) for item in raw):
        raise ValueError(f"unexpected pipeline output: {raw!r}")
    return raw


def _device_index() -> int:
    import torch

    return 0 if torch.cuda.is_available() else -1


class VectaraScorer(Scorer):
    """Vectara HHEM: is `text` supported by `reference`? Higher = more consistent.

    The model scores a (premise, hypothesis) pair. Without a premise there is nothing to
    check the text against, so this scorer needs a reference and the service skips it
    when none is given, instead of inventing a number.
    """

    name = "vectara"
    needs_reference = True
    MODEL_ID = "vectara/hallucination_evaluation_model"
    THRESHOLD = 0.5  # the model card gives no cutoff; 0.5 is a default to tune on your data

    def __init__(self) -> None:
        self._model: Any = None

    def load(self) -> None:
        from transformers import AutoModelForSequenceClassification

        self._model = AutoModelForSequenceClassification.from_pretrained(
            self.MODEL_ID, trust_remote_code=True
        )

    def score(self, text: str, reference: str | None = None) -> ScoreOutput:
        if not reference:
            raise ValueError("vectara requires a reference text")
        # predict() takes (premise, hypothesis) tuples: reference is the evidence,
        # text is the claim being checked.
        value = float(self._model.predict([(reference, text)])[0])
        label = "consistent" if value >= self.THRESHOLD else "hallucinated"
        return ScoreOutput(score=value, label=label, detail={"threshold": self.THRESHOLD})


class ToxicityScorer(Scorer):
    name = "toxicity"
    MODEL_ID = "s-nlp/roberta_toxicity_classifier"
    # The model card documents index 0 = neutral, 1 = toxic; the pipeline may expose
    # either the readable names or generic LABEL_n names.
    TOXIC_LABELS = {"toxic", "label_1"}

    def __init__(self) -> None:
        self._pipe: Any = None

    def load(self) -> None:
        from transformers import pipeline

        self._pipe = pipeline(
            "text-classification", model=self.MODEL_ID, top_k=None, device=_device_index()
        )

    def score(self, text: str, reference: str | None = None) -> ScoreOutput:
        rows = normalise_pipeline_output(self._pipe(text, truncation=True, max_length=MAX_TOKENS))
        toxic = [r["score"] for r in rows if str(r["label"]).lower() in self.TOXIC_LABELS]
        if len(toxic) != 1:
            raise ValueError(f"cannot find the toxic label in {[r['label'] for r in rows]}")
        value = float(toxic[0])
        return ScoreOutput(score=value, label="toxic" if value >= 0.5 else "neutral")


class EmotionScorer(Scorer):
    """GoEmotions (28 labels). Score = probability of the single strongest emotion."""

    name = "emotion"
    MODEL_ID = "SamLowe/roberta-base-go_emotions"

    def __init__(self) -> None:
        self._pipe: Any = None

    def load(self) -> None:
        from transformers import pipeline

        self._pipe = pipeline(
            "text-classification", model=self.MODEL_ID, top_k=None, device=_device_index()
        )

    def score(self, text: str, reference: str | None = None) -> ScoreOutput:
        rows = normalise_pipeline_output(self._pipe(text, truncation=True, max_length=MAX_TOKENS))
        top = sorted(rows, key=lambda r: r["score"], reverse=True)[:3]
        top_emotions = [{"label": str(r["label"]), "score": float(r["score"])} for r in top]
        return ScoreOutput(
            score=top_emotions[0]["score"],
            label=top_emotions[0]["label"],
            detail={"top_emotions": top_emotions},
        )
