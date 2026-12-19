import pytest

from app.ratelimit import RateLimiter
from app.scoring.fake import FakeEmotionScorer, FakeToxicityScorer, FakeVectaraScorer
from app.scoring.registry import build_scorers


def test_registry_builds_requested_scorers_without_loading_models():
    scorers = build_scorers(["vectara", "toxicity", "emotion"], "hf")
    assert [s.name for s in scorers] == ["vectara", "toxicity", "emotion"]
    assert scorers[0]._model is None  # constructing must not download weights


@pytest.mark.parametrize(
    "names", [["nope"], [], ["toxicity", "toxicity"], ["toxicity", "gibberish"]]
)
def test_registry_fails_fast_on_bad_config(names):
    with pytest.raises(ValueError):
        build_scorers(names, "fake")


def test_fake_scorers_are_deterministic_and_in_range():
    for scorer in (FakeToxicityScorer(), FakeEmotionScorer()):
        a, b = scorer.score("same text"), scorer.score("same text")
        assert a == b and 0 <= a.score <= 1
    assert FakeToxicityScorer().score("I hate you, idiot").score > 0.5
    assert FakeVectaraScorer().score("a cat", "a cat").score == 1.0


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def test_rate_limiter_window_and_per_client_isolation():
    clock = Clock()
    limiter = RateLimiter(2, 60, clock)
    assert limiter.check("a") is None and limiter.check("a") is None
    wait = limiter.check("a")
    assert wait == pytest.approx(60)
    assert limiter.check("b") is None  # other clients unaffected
    clock.now = 61
    assert limiter.check("a") is None  # window slid
