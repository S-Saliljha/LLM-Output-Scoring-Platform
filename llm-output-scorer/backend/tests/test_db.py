from datetime import timezone

from app.db import Database

RESULTS = {"a": {"status": "ok", "score": 0.5, "label": None, "detail": {}, "latency_ms": 1.0}}


def test_roundtrip_preserves_data_and_utc_timezone():
    db = Database("sqlite:///:memory:")
    saved = db.add("hello", "ref", RESULTS, 3.2)
    loaded = db.get(saved.id)
    assert loaded.text == "hello" and loaded.reference == "ref"
    assert loaded.results == RESULTS
    assert loaded.created_at.tzinfo == timezone.utc
    db.close()


def test_data_survives_a_restart(tmp_path):
    url = f"sqlite:///{tmp_path / 'sub' / 'scorer.db'}"  # parent dir is created on demand
    first = Database(url)
    first.add("persisted", None, RESULTS, 1.0)
    first.engine.dispose()
    second = Database(url)
    assert second.list(10, 0)[0].text == "persisted"
    second.close()


def test_unicode_text_roundtrips():
    db = Database("sqlite:///:memory:")
    text = "नमस्ते 👋 — ünïcode"
    assert db.get(db.add(text, None, RESULTS, 1.0).id).text == text
    db.close()


def test_count_get_missing_and_ping():
    db = Database("sqlite:///:memory:")
    assert db.count() == 0 and db.get(1) is None and db.ping()
    db.close()
