FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/models \
    DATABASE_URL=sqlite:////data/scorer.db

WORKDIR /app

# Non-root user; /data (database) and /models (downloaded weights) are mounted as volumes.
RUN useradd --create-home --uid 10001 app \
    && mkdir -p /data /models \
    && chown app:app /data /models

COPY requirements.txt requirements-ml.txt ./
# CPU-only torch wheel keeps the image far smaller than the default CUDA build.
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install -r requirements.txt -r requirements-ml.txt

COPY app ./app
COPY scripts ./scripts
COPY evals ./evals

USER app
EXPOSE 8000

# Model weights are downloaded on first start (a few minutes), hence the long start period.
# /ready only returns 200 once every model is loaded and the database answers.
HEALTHCHECK --interval=30s --timeout=5s --start-period=600s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/ready', timeout=4)"

# One worker on purpose: every worker process would load its own copy of the models.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
