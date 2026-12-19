import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.scoring.base import ScoreOutput, Scorer


class StubScorer(Scorer):
    def __init__(self, name="stub", value=0.5, needs_reference=False):
        self.name = name
        self.needs_reference = needs_reference
        self.value = value
        self.loaded = False
        self.calls = []

    def load(self):
        self.loaded = True

    def score(self, text, reference=None):
        self.calls.append((text, reference))
        return ScoreOutput(score=self.value, label="stub-label", detail={"n": len(text)})


class BoomScorer(Scorer):
    name = "boom"

    def score(self, text, reference=None):
        raise RuntimeError("model exploded")


def make_settings(**overrides) -> Settings:
    base = dict(
        model_backend="fake",
        database_url="sqlite:///:memory:",
        enabled_scorers="toxicity",
        rate_limit_per_minute=1000,
    )
    base.update(overrides)
    return Settings(**base)


@pytest.fixture
def stub_scorers():
    return [StubScorer("alpha", 0.25), StubScorer("beta", 0.75), StubScorer("ref", 0.9, True)]


@pytest.fixture
def client(stub_scorers):
    app = create_app(make_settings(), scorers=stub_scorers)
    with TestClient(app) as c:
        yield c
