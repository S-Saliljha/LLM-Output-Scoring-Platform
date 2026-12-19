"""Application factory.

    uvicorn app.main:app            # real models (MODEL_BACKEND=hf, the default)
    MODEL_BACKEND=fake uvicorn app.main:app   # UI demo without downloading models
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import Settings, get_settings
from .db import Database
from .metrics import MetricsMiddleware
from .ratelimit import RateLimiter
from .routes import api, ops
from .scoring.base import Scorer
from .scoring.registry import build_scorers
from .scoring.service import ScoringService

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None, scorers: list[Scorer] | None = None) -> FastAPI:
    """Build the app. `scorers` lets tests inject their own implementations."""
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Fail fast: a deployment with a model that cannot load should crash and be restarted,
        # not run and answer every request with errors.
        app.state.service.load_all()
        app.state.ready = True
        logger.info("ready: scorers=%s", [s.name for s in app.state.service.scorers])
        yield
        app.state.db.close()

    app = FastAPI(
        title="LLM Output Scorer",
        version="1.0.0",
        description="Scores text (e.g. LLM output) with ML models, logs every analysis and "
        "serves the history. See docs/API.md.",
        lifespan=lifespan,
    )
    if scorers is None:
        scorers = build_scorers(settings.scorer_names, settings.model_backend)

    app.state.settings = settings
    app.state.service = ScoringService(scorers)
    app.state.db = Database(settings.database_url)
    app.state.limiter = RateLimiter(settings.rate_limit_per_minute)
    app.state.ready = False

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    app.add_middleware(MetricsMiddleware)  # added last = outermost, so it also times CORS/errors

    app.include_router(api)
    app.include_router(ops)
    return app


def _default_app() -> FastAPI:
    return create_app()


app = _default_app()
