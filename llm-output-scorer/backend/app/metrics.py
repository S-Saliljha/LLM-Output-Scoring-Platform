"""Prometheus metrics and the ASGI middleware that feeds them.

Metrics are module-level singletons (prometheus_client rejects duplicate registration),
so create_app() can be called many times, e.g. once per test.
"""

from __future__ import annotations

import time

from prometheus_client import Counter, Histogram
from starlette.types import ASGIApp, Message, Receive, Scope, Send

HTTP_REQUESTS = Counter(
    "http_requests_total", "HTTP requests handled", ["method", "path", "status"]
)
HTTP_LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
SCORER_LATENCY = Histogram(
    "scorer_duration_seconds",
    "Per-scorer inference time in seconds",
    ["scorer"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
SCORER_OUTCOMES = Counter(
    "scorer_outcomes_total", "Scorer results by status (ok, skipped, error)", ["scorer", "status"]
)

_SKIP_PATHS = {"/metrics"}


class MetricsMiddleware:
    """Pure ASGI middleware: records count and latency per *route template*.

    Labelling by template ("/v1/history/{analysis_id}") rather than the raw URL keeps
    label cardinality bounded; unmatched URLs (404s, scanners) collapse into "unmatched".
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] in _SKIP_PATHS:
            await self.app(scope, receive, send)
            return

        status = 500
        started = time.perf_counter()

        async def send_wrapper(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            route = scope.get("route")
            # 404 -> "unmatched"; framework routes without a template (/openapi.json, /docs) -> "other"
            path = getattr(route, "path", None) or ("unmatched" if status == 404 else "other")
            method = scope["method"]
            HTTP_REQUESTS.labels(method, path, str(status)).inc()
            HTTP_LATENCY.labels(method, path).observe(time.perf_counter() - started)
