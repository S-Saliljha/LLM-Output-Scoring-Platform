# LLM Output Scorer

A REST API and web dashboard that scores a piece of text (for example an LLM's answer) with open-source Hugging Face models, logs every analysis to a database, and shows the history as a table and a time-series chart.

- **Hallucination / factual consistency**: [`vectara/hallucination_evaluation_model`](https://huggingface.co/vectara/hallucination_evaluation_model) (HHEM). Compares the text against a source (`reference`).
- **Toxicity**: [`s-nlp/roberta_toxicity_classifier`](https://huggingface.co/s-nlp/roberta_toxicity_classifier)
- **Emotion** (optional): [`SamLowe/roberta-base-go_emotions`](https://huggingface.co/SamLowe/roberta-base-go_emotions)

Which models run is configuration (`ENABLED_SCORERS`); adding another is one small class (see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)).

**Stack:** Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2 (SQLite), PyTorch + Transformers, Prometheus · React 18, Vite, Recharts · Docker Compose, nginx, GitHub Actions.

## Design choices worth knowing

- **A failed model is reported as a failure, never as a number.** Each scorer returns `status: ok | skipped | error`; a failure has `score: null`. One broken model does not fail the request.
- **The hallucination model needs a source text.** HHEM scores whether a claim is supported by a *premise*. Calling it with only the claim is meaningless, so without a `reference` that scorer is reported as `skipped` instead of returning a made-up score.
- **Models load once at startup and the service fails fast** if one cannot load; `/ready` reports readiness.
- **Metrics are labelled by route template** (`/v1/history/{analysis_id}`), keeping Prometheus cardinality bounded.
- **Request text is never written to logs** (it is stored in the DB; see limitations).

Full rationale and trade-offs: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). API reference: [docs/API.md](docs/API.md).

## Quick start (Docker)

```bash
docker compose up --build
```

- UI: http://localhost:8080
- API docs (Swagger): http://localhost:8000/docs
- Optional Prometheus: `docker compose --profile monitoring up` → http://localhost:9090

The **first start downloads the model weights** (roughly 1-2 GB, several minutes) into the `hf-cache` volume; the UI container waits until the API reports ready. Later starts reuse the cache. To try the UI instantly without downloading anything, use the demo stand-ins (their numbers are **not real model output**):

```bash
MODEL_BACKEND=fake docker compose up --build
```

## Run locally

Backend (Python 3.11+):

```bash
cd backend
python -m venv venv && source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt -r requirements-ml.txt
uvicorn app.main:app --reload                         # real models
# MODEL_BACKEND=fake uvicorn app.main:app --reload    # demo stand-ins, no downloads
```

Frontend (Node 20+):

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173, proxies /api to localhost:8000
```

Try it:

```bash
curl -X POST localhost:8000/v1/score -H 'Content-Type: application/json' \
  -d '{"text": "A bloke swigs alcohol at a pub", "reference": "A man walks into a bar and buys a drink"}'
```

## Configuration

See [.env.example](.env.example). Main settings: `MODEL_BACKEND` (`hf`|`fake`), `ENABLED_SCORERS`, `DATABASE_URL`, `RATE_LIMIT_PER_MINUTE`, `TRUST_FORWARDED_FOR`, `CORS_ORIGINS`.

## Quality checks

| What | Command | Result when last run |
|---|---|---|
| Backend tests (API, service, DB, scorer parsing, rate limit, metrics, eval maths) | `cd backend && pytest` | 59 passed, 97% line coverage |
| Frontend unit tests (chart/table data shaping) | `cd frontend && npm test` | 7 passed |
| Production build | `cd frontend && npm run build` | succeeds |
| Model quality on labelled examples | `cd backend && python -m scripts.eval_models` | writes `backend/results/eval.md` |
| Load test of the running API | `cd backend && python -m scripts.benchmark --url http://localhost:8000` | see below |

**What the tests do and do not prove.** Backend tests run against stub scorers and against *mocked* model objects, so they verify our logic (parsing model output, label mapping, failure isolation, thresholds, persistence, validation, metrics) without downloading weights. The lines that actually download and load the models (`load()` in `app/scoring/hf.py`) are not covered by tests. Real model behaviour is measured by `scripts/eval_models.py`, on the small hand-written sets in [backend/evals](backend/evals/README.md): 40 toxicity and 30 consistency examples. Treat that as an integration smoke test, not a benchmark.

**API overhead benchmark.** With `MODEL_BACKEND=fake` (so no inference time), 400 requests at concurrency 4 against a single uvicorn process on a 2-vCPU sandbox gave about 390 req/s with p50 7.7 ms, p95 18.9 ms, p99 63.8 ms and 0 failures. That measures HTTP, validation, rate limiting and the database write only. **Real-model latency depends on your CPU/GPU**: run the benchmark with `MODEL_BACKEND=hf` and set `RATE_LIMIT_PER_MINUTE` high enough that you are not measuring 429s.

## Limitations

No authentication; text stored in plaintext with no retention policy; inputs beyond 512 tokens are truncated by the classifiers; English-only models; default 0.5 thresholds are untuned; SQLite and the in-memory rate limiter assume a single instance. Details and the scale-out path are in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Project layout

```
backend/    FastAPI app (app/), tests, eval + benchmark scripts, Dockerfile
frontend/   React dashboard, nginx config, Dockerfile
docs/       API reference and architecture notes
prometheus/ scrape config for the optional monitoring profile
```
