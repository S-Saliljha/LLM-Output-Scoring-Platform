"""Load-test a running API and report latency percentiles and throughput.

    python -m scripts.benchmark --url http://localhost:8000 --requests 200 --concurrency 4

Numbers depend entirely on your hardware and on MODEL_BACKEND: with `fake` you measure the
HTTP + validation + database overhead only; with `hf` you measure real inference.
The server's rate limit must be raised (RATE_LIMIT_PER_MINUTE) or you will mostly measure 429s.
"""

from __future__ import annotations

import argparse
import time
from concurrent.futures import ThreadPoolExecutor

import httpx

from scripts.evalkit import percentile

SAMPLES = [
    "I like you. I love you",
    "The quarterly report shows revenue grew by twelve percent year over year.",
    "You are a worthless idiot and everyone knows it.",
    "Please review the pull request when you have time.",
]


def one_request(client: httpx.Client, url: str, i: int) -> tuple[float, int]:
    payload = {"text": SAMPLES[i % len(SAMPLES)], "reference": "Revenue grew twelve percent."}
    started = time.perf_counter()
    try:
        status = client.post(f"{url}/v1/score", json=payload, timeout=120).status_code
    except httpx.HTTPError:
        status = 0
    return (time.perf_counter() - started) * 1000, status


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--requests", type=int, default=200)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--warmup", type=int, default=10)
    args = parser.parse_args()

    with httpx.Client() as client:
        for i in range(args.warmup):  # first calls pay one-off costs (lazy init, caches)
            one_request(client, args.url, i)

        started = time.perf_counter()
        with ThreadPoolExecutor(args.concurrency) as pool:
            results = list(pool.map(lambda i: one_request(client, args.url, i), range(args.requests)))
        wall = time.perf_counter() - started

    ok = [ms for ms, status in results if status == 201]
    failures = len(results) - len(ok)
    print(f"requests={args.requests} concurrency={args.concurrency} failures={failures}")
    if not ok:
        raise SystemExit("every request failed; check the URL and the rate limit")
    print(f"throughput : {len(ok) / wall:.1f} req/s")
    for pct in (50, 95, 99):
        print(f"latency p{pct:<2}: {percentile(ok, pct):.1f} ms")
    print(f"latency max: {max(ok):.1f} ms")


if __name__ == "__main__":
    main()
