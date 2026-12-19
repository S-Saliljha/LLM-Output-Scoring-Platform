"""HTTP routes. Handlers are plain `def` so FastAPI runs the CPU-bound model calls in its
thread pool instead of blocking the event loop."""

from __future__ import annotations

import logging
import time
from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from .db import AnalysisRecord
from .ratelimit import enforce_rate_limit
from .schemas import (
    AnalysisOut,
    HealthOut,
    HistoryOut,
    ScoreRequest,
    ScorerStats,
    StatsOut,
)

logger = logging.getLogger(__name__)

STATS_WINDOW = 1000

api = APIRouter(prefix="/v1", tags=["analysis"])
ops = APIRouter(tags=["operations"])


def _to_out(record: AnalysisRecord) -> AnalysisOut:
    return AnalysisOut.model_validate(asdict(record))


@api.post(
    "/score",
    response_model=AnalysisOut,
    status_code=201,
    dependencies=[Depends(enforce_rate_limit)],
    summary="Score a text with every enabled model and log the result",
)
def score(payload: ScoreRequest, request: Request, response: Response) -> AnalysisOut:
    state = request.app.state
    started = time.perf_counter()
    results = state.service.analyze(payload.text, payload.reference)
    total_ms = round((time.perf_counter() - started) * 1000, 2)
    record = state.db.add(
        payload.text, payload.reference, {k: asdict(v) for k, v in results.items()}, total_ms
    )
    # Log sizes and ids, never the text itself: inputs may contain personal data.
    logger.info("analysis id=%s chars=%d total_ms=%.1f", record.id, len(payload.text), total_ms)
    response.headers["Location"] = f"/v1/history/{record.id}"
    return _to_out(record)


@api.get("/history", response_model=HistoryOut, summary="Past analyses, newest first")
def history(
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> HistoryOut:
    db = request.app.state.db
    items = [_to_out(r) for r in db.list(limit, offset)]
    return HistoryOut(items=items, total=db.count(), limit=limit, offset=offset)


@api.get("/history/{analysis_id}", response_model=AnalysisOut, summary="One past analysis")
def history_item(analysis_id: int, request: Request) -> AnalysisOut:
    record = request.app.state.db.get(analysis_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"analysis {analysis_id} not found")
    return _to_out(record)


@api.get("/stats", response_model=StatsOut, summary="Aggregates over the most recent analyses")
def stats(request: Request) -> StatsOut:
    db = request.app.state.db
    recent = db.list(STATS_WINDOW, 0)
    per_scorer: dict[str, dict[str, list[float] | dict[str, int]]] = {}
    for scorer in request.app.state.service.scorers:
        per_scorer[scorer.name] = {"scores": [], "latencies": [], "status": {}}
    for record in recent:
        for name, result in record.results.items():
            bucket = per_scorer.get(name)
            if bucket is None:  # scorer was disabled after this row was written
                continue
            counts = bucket["status"]
            counts[result["status"]] = counts.get(result["status"], 0) + 1  # type: ignore[index]
            if result["status"] == "ok":
                bucket["scores"].append(result["score"])  # type: ignore[union-attr]
                bucket["latencies"].append(result["latency_ms"])  # type: ignore[union-attr]

    def mean(values: list[float]) -> float | None:
        return round(sum(values) / len(values), 4) if values else None

    scorers = {
        name: ScorerStats(
            ok=b["status"].get("ok", 0),  # type: ignore[union-attr]
            skipped=b["status"].get("skipped", 0),  # type: ignore[union-attr]
            error=b["status"].get("error", 0),  # type: ignore[union-attr]
            mean_score=mean(b["scores"]),  # type: ignore[arg-type]
            mean_latency_ms=mean(b["latencies"]),  # type: ignore[arg-type]
        )
        for name, b in per_scorer.items()
    }
    return StatsOut(total_analyses=db.count(), window=STATS_WINDOW, scorers=scorers)


@ops.get("/health", response_model=HealthOut, summary="Liveness: the process is up")
def health() -> HealthOut:
    return HealthOut(status="ok")


@ops.get(
    "/ready",
    response_model=HealthOut,
    responses={503: {"model": HealthOut}},
    summary="Readiness: models loaded and database reachable",
)
def ready(request: Request) -> Response:
    state = request.app.state
    if not state.ready:
        return JSONResponse({"status": "unavailable", "detail": "models still loading"}, 503)
    if not state.db.ping():
        return JSONResponse({"status": "unavailable", "detail": "database unreachable"}, 503)
    return JSONResponse({"status": "ok", "detail": None})


@ops.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
