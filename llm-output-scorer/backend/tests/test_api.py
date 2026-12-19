import pytest
from fastapi.testclient import TestClient

from app.main import create_app

from .conftest import BoomScorer, StubScorer, make_settings


def test_score_returns_all_scorers_and_persists(client):
    r = client.post("/v1/score", json={"text": "I like you. I love you"})
    assert r.status_code == 201
    body = r.json()
    assert body["text"] == "I like you. I love you"
    assert body["results"]["alpha"]["score"] == 0.25
    assert body["results"]["beta"]["status"] == "ok"
    assert r.headers["location"] == f"/v1/history/{body['id']}"
    assert client.get(f"/v1/history/{body['id']}").json() == body


def test_reference_scorer_skipped_then_used(client):
    without = client.post("/v1/score", json={"text": "claim"}).json()
    assert without["results"]["ref"]["status"] == "skipped"
    with_ref = client.post("/v1/score", json={"text": "claim", "reference": "evidence"}).json()
    assert with_ref["results"]["ref"]["score"] == 0.9


def test_blank_reference_is_treated_as_missing(client):
    body = client.post("/v1/score", json={"text": "claim", "reference": "   "}).json()
    assert body["reference"] is None
    assert body["results"]["ref"]["status"] == "skipped"


@pytest.mark.parametrize(
    "payload",
    [{}, {"text": ""}, {"text": "   \n"}, {"text": 123}, {"text": "x" * 10_001}],
)
def test_invalid_input_is_rejected_with_422(client, payload):
    assert client.post("/v1/score", json=payload).status_code == 422


def test_failing_scorer_still_returns_201_with_error_entry():
    app = create_app(make_settings(), scorers=[BoomScorer(), StubScorer("ok", 0.3)])
    with TestClient(app) as c:
        r = c.post("/v1/score", json={"text": "hi"})
    assert r.status_code == 201
    assert r.json()["results"]["boom"]["status"] == "error"
    assert r.json()["results"]["ok"]["score"] == 0.3


def test_history_is_newest_first_and_paginates(client):
    ids = [client.post("/v1/score", json={"text": f"t{i}"}).json()["id"] for i in range(5)]
    page = client.get("/v1/history", params={"limit": 2}).json()
    assert page["total"] == 5
    assert [i["id"] for i in page["items"]] == [ids[4], ids[3]]
    second = client.get("/v1/history", params={"limit": 2, "offset": 2}).json()
    assert [i["id"] for i in second["items"]] == [ids[2], ids[1]]


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 201}, {"offset": -1}])
def test_history_rejects_bad_paging(client, params):
    assert client.get("/v1/history", params=params).status_code == 422


def test_history_item_404(client):
    r = client.get("/v1/history/9999")
    assert r.status_code == 404


def test_stats_aggregate_status_and_means(client):
    client.post("/v1/score", json={"text": "a"})
    client.post("/v1/score", json={"text": "b", "reference": "r"})
    stats = client.get("/v1/stats").json()
    assert stats["total_analyses"] == 2
    assert stats["scorers"]["alpha"]["ok"] == 2
    assert stats["scorers"]["alpha"]["mean_score"] == 0.25
    assert stats["scorers"]["ref"]["ok"] == 1 and stats["scorers"]["ref"]["skipped"] == 1


def test_health_and_ready(client):
    assert client.get("/health").json() == {"status": "ok", "detail": None}
    assert client.get("/ready").status_code == 200


def test_not_ready_before_startup_completes(stub_scorers):
    app = create_app(make_settings(), scorers=stub_scorers)
    # no `with TestClient(...)`, so lifespan (model loading) has not run
    assert TestClient(app).get("/ready").status_code == 503
    app.state.db.close()


def test_models_are_loaded_once_at_startup_not_per_request(stub_scorers):
    app = create_app(make_settings(), scorers=stub_scorers)
    with TestClient(app) as c:
        assert all(s.loaded for s in stub_scorers)
        c.post("/v1/score", json={"text": "x"})


def test_metrics_use_route_templates_and_collapse_unknown_paths(client):
    item = client.post("/v1/score", json={"text": "m"}).json()
    client.get(f"/v1/history/{item['id']}")
    client.get("/definitely/not/a/route")
    text = client.get("/metrics").text
    assert 'path="/v1/history/{analysis_id}"' in text
    assert 'path="unmatched"' in text
    assert f"/v1/history/{item['id']}" not in text  # no per-id label explosion
    assert 'scorer_outcomes_total{scorer="alpha",status="ok"}' in text


def test_forwarded_for_only_trusted_when_configured(stub_scorers):
    """Behind nginx every request comes from the proxy's IP; the real client is in the header.
    With the setting off, a spoofed header must NOT let a client dodge the limit."""
    headers = lambda ip: {"X-Forwarded-For": ip}  # noqa: E731
    trusted = create_app(
        make_settings(rate_limit_per_minute=1, trust_forwarded_for=True), scorers=stub_scorers
    )
    with TestClient(trusted) as c:
        assert c.post("/v1/score", json={"text": "a"}, headers=headers("1.1.1.1")).status_code == 201
        assert c.post("/v1/score", json={"text": "a"}, headers=headers("2.2.2.2")).status_code == 201
        assert c.post("/v1/score", json={"text": "a"}, headers=headers("1.1.1.1")).status_code == 429
    untrusted = create_app(make_settings(rate_limit_per_minute=1), scorers=stub_scorers)
    with TestClient(untrusted) as c:
        assert c.post("/v1/score", json={"text": "a"}, headers=headers("1.1.1.1")).status_code == 201
        assert c.post("/v1/score", json={"text": "a"}, headers=headers("2.2.2.2")).status_code == 429


def test_rate_limit_returns_429_with_retry_after(stub_scorers):
    app = create_app(make_settings(rate_limit_per_minute=2), scorers=stub_scorers)
    with TestClient(app) as c:
        assert c.post("/v1/score", json={"text": "1"}).status_code == 201
        assert c.post("/v1/score", json={"text": "2"}).status_code == 201
        blocked = c.post("/v1/score", json={"text": "3"})
        assert blocked.status_code == 429
        assert int(blocked.headers["retry-after"]) >= 1
        assert c.get("/v1/history").status_code == 200  # reads are not limited
