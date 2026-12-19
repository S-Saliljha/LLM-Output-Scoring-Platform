"""Tests the parsing/decision logic of the real scorers against *mocked* model objects.

They prove our code handles the documented output shapes. They do NOT prove the real
models behave; that needs `scripts/eval_models.py` run with the weights downloaded.
"""

import pytest

from app.scoring.hf import (
    EmotionScorer,
    ToxicityScorer,
    VectaraScorer,
    normalise_pipeline_output,
)


class FakePipe:
    def __init__(self, output):
        self.output = output
        self.kwargs = None

    def __call__(self, text, **kwargs):
        self.kwargs = kwargs
        return self.output


class FakeHHEM:
    def __init__(self, value):
        self.value = value
        self.pairs = None

    def predict(self, pairs):
        self.pairs = pairs
        return [self.value]  # real model returns a tensor; float() works on both


FLAT = [{"label": "neutral", "score": 0.1}, {"label": "toxic", "score": 0.9}]


def test_normalise_accepts_flat_and_nested_shapes():
    assert normalise_pipeline_output(FLAT) == FLAT
    assert normalise_pipeline_output([FLAT]) == FLAT


@pytest.mark.parametrize("bad", [None, [], "toxic", [1, 2], [[]]])
def test_normalise_rejects_unexpected_shapes(bad):
    with pytest.raises(ValueError):
        normalise_pipeline_output(bad)


def test_toxicity_reads_toxic_probability_not_top_label():
    scorer = ToxicityScorer()
    scorer._pipe = FakePipe([[{"label": "neutral", "score": 0.97}, {"label": "toxic", "score": 0.03}]])
    out = scorer.score("you are lovely")
    assert out.score == pytest.approx(0.03) and out.label == "neutral"


def test_toxicity_accepts_generic_label_names():
    scorer = ToxicityScorer()
    scorer._pipe = FakePipe([{"label": "LABEL_0", "score": 0.2}, {"label": "LABEL_1", "score": 0.8}])
    out = scorer.score("x")
    assert out.score == pytest.approx(0.8) and out.label == "toxic"


def test_toxicity_errors_if_label_missing_instead_of_guessing():
    scorer = ToxicityScorer()
    scorer._pipe = FakePipe([{"label": "foo", "score": 1.0}])
    with pytest.raises(ValueError):
        scorer.score("x")


def test_toxicity_truncates_long_input():
    scorer = ToxicityScorer()
    scorer._pipe = FakePipe(FLAT)
    scorer.score("word " * 5000)
    assert scorer._pipe.kwargs == {"truncation": True, "max_length": 512}


def test_emotion_returns_top_three_sorted():
    scorer = EmotionScorer()
    scorer._pipe = FakePipe(
        [
            {"label": "joy", "score": 0.05},
            {"label": "love", "score": 0.955},
            {"label": "admiration", "score": 0.2},
            {"label": "anger", "score": 0.01},
        ]
    )
    out = scorer.score("I like you. I love you")
    assert (out.label, out.score) == ("love", pytest.approx(0.955))
    assert [e["label"] for e in out.detail["top_emotions"]] == ["love", "admiration", "joy"]


def test_vectara_passes_reference_as_premise_and_text_as_hypothesis():
    scorer = VectaraScorer()
    scorer._model = FakeHHEM(0.82)
    out = scorer.score("A bloke swigs alcohol at a pub", "A man walks into a bar and buys a drink")
    assert scorer._model.pairs == [("A man walks into a bar and buys a drink", "A bloke swigs alcohol at a pub")]
    assert out.label == "consistent" and out.score == pytest.approx(0.82)


@pytest.mark.parametrize("value,label", [(0.49, "hallucinated"), (0.5, "consistent")])
def test_vectara_threshold_boundary(value, label):
    scorer = VectaraScorer()
    scorer._model = FakeHHEM(value)
    assert scorer.score("t", "r").label == label


def test_vectara_refuses_to_score_without_reference():
    scorer = VectaraScorer()
    scorer._model = FakeHHEM(0.9)
    with pytest.raises(ValueError):
        scorer.score("claim")
    assert scorer._model.pairs is None
