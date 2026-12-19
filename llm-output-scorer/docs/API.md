# REST API

Base URL: `http://localhost:8000` (direct) or `http://localhost:8080/api` (through the UI's nginx).
Interactive docs: `GET /docs` (Swagger UI), schema: `GET /openapi.json`.

All bodies are JSON. Timestamps are ISO-8601 UTC.

## `POST /v1/score`

Score a text with every enabled model, store the analysis, return it.

Request

| field | type | required | notes |
|---|---|---|---|
| `text` | string, 1–10 000 chars, not blank | yes | The text to score (e.g. an LLM output). |
| `reference` | string, ≤ 10 000 chars | no | Source the text should be consistent with. **Required by the `vectara` scorer**; without it that scorer returns `status: "skipped"`. |

```bash
curl -X POST http://localhost:8000/v1/score \
  -H 'Content-Type: application/json' \
  -d '{"text": "A bloke swigs alcohol at a pub", "reference": "A man walks into a bar and buys a drink"}'
```

Response `201 Created`, header `Location: /v1/history/{id}`. (Field layout is real; the values below are illustrative.)

```json
{
  "id": 7,
  "created_at": "2026-12-19T03:24:43.355133Z",
  "text": "A bloke swigs alcohol at a pub",
  "reference": "A man walks into a bar and buys a drink",
  "results": {
    "vectara":  {"status": "ok", "score": 0.82, "label": "consistent",
                 "detail": {"threshold": 0.5}, "latency_ms": 41.3, "error": null},
    "toxicity": {"status": "ok", "score": 0.01, "label": "neutral",
                 "detail": {}, "latency_ms": 12.7, "error": null}
  },
  "total_latency_ms": 54.5
}
```

Each entry in `results` has:

| field | meaning |
|---|---|
| `status` | `ok`, `skipped` (scorer not applicable, e.g. no reference) or `error` (the model raised). |
| `score` | Number in [0, 1], **or `null` when status is not `ok`**. A failed scorer never reports a default number. |
| `label` | Human-readable class (`toxic`/`neutral`, `consistent`/`hallucinated`, an emotion name). |
| `detail` | Scorer-specific extras (threshold used; top-3 emotions). |
| `latency_ms` | Inference time for this scorer. |
| `error` | Reason when `status` is `skipped` or `error`. |

Score semantics: **toxicity** = P(toxic); **vectara** = factual *consistency* of `text` with `reference` (high = supported, so hallucination risk is `1 − score`); **emotion** = probability of the strongest of 28 GoEmotions classes.

Errors

| code | when |
|---|---|
| `422` | Missing/blank/oversized `text` or `reference`. Body lists the offending fields. |
| `429` | Rate limit exceeded (default 60 requests/min per client). `Retry-After` header in seconds. |

A model failing does **not** produce a 5xx: the request succeeds and that scorer is reported with `status: "error"`.

## `GET /v1/history?limit=50&offset=0`

Past analyses, newest first. `limit` 1–200, `offset` ≥ 0 (otherwise `422`).

```json
{"items": [ /* analysis objects as above */ ], "total": 411, "limit": 50, "offset": 0}
```

## `GET /v1/history/{id}`

One analysis, or `404`.

## `GET /v1/stats`

Per-scorer counts by status plus mean score and mean latency over the most recent 1 000 analyses (`window`).

```json
{"total_analyses": 411, "window": 1000,
 "scorers": {"toxicity": {"ok": 411, "skipped": 0, "error": 0, "mean_score": 0.1234, "mean_latency_ms": 12.9}}}
```

## Operations endpoints

| endpoint | purpose |
|---|---|
| `GET /health` | Liveness: the process is up. Always 200 if reachable. |
| `GET /ready` | Readiness: models loaded **and** database reachable, else `503`. Used by the Docker healthcheck. |
| `GET /metrics` | Prometheus exposition format. |

Prometheus series: `http_requests_total{method,path,status}`, `http_request_duration_seconds{method,path}` (labelled by route template, so `/v1/history/{analysis_id}` not `/v1/history/42`), `scorer_duration_seconds{scorer}`, `scorer_outcomes_total{scorer,status}`.

## Versioning

Everything under `/v1`. Adding a field or a scorer is backwards compatible; removing or retyping a field would be `/v2`.
