from app.scoring.base import ScoreOutput, Scorer
from app.scoring.service import ScoringService

from .conftest import BoomScorer, StubScorer


def test_all_scorers_run_and_report_latency():
    service = ScoringService([StubScorer("a", 0.1), StubScorer("b", 0.9)])
    results = service.analyze("hello")
    assert set(results) == {"a", "b"}
    assert results["a"].status == "ok" and results["a"].score == 0.1
    assert results["b"].score == 0.9
    assert results["a"].latency_ms >= 0


def test_reference_scorer_is_skipped_without_reference_not_defaulted():
    ref = StubScorer("ref", 0.9, needs_reference=True)
    results = ScoringService([ref]).analyze("claim")
    assert results["ref"].status == "skipped"
    assert results["ref"].score is None  # no invented 0.0
    assert ref.calls == []  # the model was never invoked


def test_reference_scorer_receives_reference_when_given():
    ref = StubScorer("ref", 0.9, needs_reference=True)
    results = ScoringService([ref]).analyze("claim", "evidence")
    assert results["ref"].status == "ok"
    assert ref.calls == [("claim", "evidence")]


def test_one_failing_scorer_does_not_fail_the_others():
    results = ScoringService([BoomScorer(), StubScorer("ok", 0.4)]).analyze("x")
    assert results["boom"].status == "error"
    assert results["boom"].score is None
    assert "RuntimeError" in results["boom"].error
    assert results["ok"].status == "ok"


def test_out_of_range_score_is_an_error_not_stored():
    class Bad(Scorer):
        name = "bad"

        def score(self, text, reference=None):
            return ScoreOutput(score=1.7)

    result = ScoringService([Bad()]).analyze("x")["bad"]
    assert result.status == "error" and result.score is None


def test_load_all_loads_every_scorer():
    scorers = [StubScorer("a"), StubScorer("b")]
    ScoringService(scorers).load_all()
    assert all(s.loaded for s in scorers)
