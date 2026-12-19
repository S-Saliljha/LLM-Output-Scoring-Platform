# Architecture

```mermaid
flowchart LR
    Browser -->|/api/*| Nginx
    Nginx -->|static files| Browser
    Nginx -->|proxy, X-Forwarded-For set| API[FastAPI]
    API --> RL[Rate limiter]
    RL --> SVC[ScoringService]
    SVC --> S1[Vectara HHEM]
    SVC --> S2[Toxicity]
    SVC --> S3[Emotion]
    API --> DB[(SQLite via SQLAlchemy)]
    Prom[Prometheus] -->|scrape /metrics| API
```

## Request flow (`POST /v1/score`)

1. Metrics middleware starts a timer (outermost layer, so it also times validation failures and 429s).
2. Pydantic validates the body (non-blank text, size caps) → `422` on failure.
3. The rate-limit dependency checks the client's sliding window → `429` + `Retry-After`.
4. `ScoringService.analyze` runs each scorer. A scorer that needs a reference and has none is **skipped**; one that raises is recorded as **error**; neither affects the others.
5. The analysis (text, reference, per-scorer results, total latency) is written to the database in one row.
6. The stored record is returned with `201` and a `Location` header.

## Layout

| Module | Responsibility |
|---|---|
| `app/main.py` | App factory, startup model loading, middleware wiring |
| `app/routes.py` | HTTP handlers only: no model or SQL logic |
| `app/scoring/base.py` | `Scorer` interface: `load()` once, `score(text, reference)` per request |
| `app/scoring/hf.py` | Real Hugging Face scorers (torch imported lazily) |
| `app/scoring/fake.py` | Deterministic stand-ins for demos/CI |
| `app/scoring/service.py` | Runs scorers, isolates failures, records latency/outcomes |
| `app/db.py` | SQLAlchemy model + repository |
| `app/metrics.py` | Prometheus metrics + ASGI middleware |
| `app/ratelimit.py` | Per-client sliding-window limiter |

Adding a model = one class implementing `Scorer` + one line in `registry.py`; routes, storage and the UI pick it up automatically (the UI builds its columns and chart lines from the response).

## Decisions and trade-offs

| Decision | Why | Cost / alternative |
|---|---|---|
| **Failures are `status: "error"` with `score: null`, never a default 0.0** | A plausible-looking default is indistinguishable from a real low score, and silently corrupts the history and charts. | Clients must handle nulls. |
| **Hallucination scorer takes a `reference`; skipped without one** | The Vectara model judges whether a *hypothesis* is supported by a *premise*. With no premise there is nothing to judge. | A single-string call gets no hallucination score. A real deployment would pass the retrieved context or the user's source document. |
| **Models load at startup and the app fails fast if one can't** | Keeps request latency free of load time; a broken deploy crashes and restarts instead of serving errors. `/ready` flips to 200 only afterwards. | First start takes minutes while weights download (cached in a volume). |
| **Sync handlers (`def`), one uvicorn worker** | Inference is CPU-bound; FastAPI runs sync handlers in a thread pool so the event loop stays free. Several workers would each load a full copy of every model. | Throughput is bounded by one process. Scale with replicas, a GPU, or a separate inference service with batching. |
| **Per-scorer results stored as a JSON column** | Scorers are configurable, so a fixed column per model would need a migration for every addition. | No per-scorer SQL aggregation (`/v1/stats` aggregates the last 1 000 rows in Python). At scale: a `scores(analysis_id, scorer, status, score)` table. |
| **SQLite by default** | Zero setup for a self-contained project. | Single writer; set `DATABASE_URL` to Postgres for concurrent deployments (SQLAlchemy abstracts the rest; add a driver such as `psycopg`). No migrations tool yet (`create_all` at startup). |
| **In-memory rate limiter** | No extra service. | Per-process: N replicas give N× the limit. Move to the gateway or Redis. `X-Forwarded-For` is only trusted when `TRUST_FORWARDED_FOR=true`, and nginx overwrites it. |
| **Metrics labelled by route template** | Raw URLs would create one time series per history id and let scanners blow up cardinality. | None significant. |
| **Request text is never logged** | Inputs may hold personal data. Logs carry ids, lengths and timings. | The text *is* stored in the database; see below. |

## Known limitations

- **No authentication.** Put it behind an API gateway or add a key check before exposing it.
- **Text is stored in plaintext** and there is no retention policy or delete endpoint.
- **Inputs over 512 tokens are truncated** for the classifier models; the API accepts up to 10 000 characters, so long inputs are scored on their beginning only.
- **Thresholds are defaults** (0.5), not tuned. The Vectara model card gives none.
- **English only**: the underlying models are English models.
- Real-model behaviour is only verified by `scripts/eval_models.py` on a small hand-written set (see `backend/evals/README.md`).
