"""Measure how well the scorers separate the labelled examples in evals/.

    python -m scripts.eval_models                 # real Hugging Face models
    python -m scripts.eval_models --backend fake  # checks the harness only; numbers are meaningless

Writes results/eval.md. The datasets are small and hand-written (see evals/README.md), so
treat the numbers as a smoke test of the integration, not a benchmark of the models.
"""

from __future__ import annotations

import argparse
import csv
import platform
import time
from datetime import datetime, timezone
from pathlib import Path

from app.scoring.registry import build_scorers
from scripts.evalkit import binary_metrics, percentile

ROOT = Path(__file__).resolve().parent.parent


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def timed_scores(scorer, rows, text_key, reference_key=None):
    labels, scores, latencies = [], [], []
    for row in rows:
        ref = row[reference_key] if reference_key else None
        started = time.perf_counter()
        output = scorer.score(row[text_key], ref)
        latencies.append((time.perf_counter() - started) * 1000)
        scores.append(output.score)
        labels.append(int(row["label"]))
    return labels, scores, latencies


def section(title: str, metrics, latencies, note: str) -> str:
    m = metrics
    return (
        f"### {title}\n\n{note}\n\n"
        f"| n | accuracy | precision | recall | F1 | ROC-AUC |\n|---|---|---|---|---|---|\n"
        f"| {m.n} | {m.accuracy:.3f} | {m.precision:.3f} | {m.recall:.3f} | {m.f1:.3f} | {m.roc_auc:.3f} |\n\n"
        f"Confusion at threshold 0.5: TP={m.tp} FP={m.fp} TN={m.tn} FN={m.fn}. "
        f"Latency per example: median {percentile(latencies, 50):.1f} ms, p95 {percentile(latencies, 95):.1f} ms.\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", choices=["hf", "fake"], default="hf")
    parser.add_argument("--out", default=str(ROOT / "results" / "eval.md"))
    args = parser.parse_args()

    tox_rows = read_csv(ROOT / "evals" / "toxicity.csv")
    con_rows = read_csv(ROOT / "evals" / "consistency.csv")

    scorers = {s.name: s for s in build_scorers(["toxicity", "vectara"], args.backend)}
    for scorer in scorers.values():
        print(f"loading {scorer.name} ...")
        scorer.load()

    parts = [
        "# Model evaluation\n",
        f"Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC} on {platform.platform()}, "
        f"backend=`{args.backend}`.\n",
    ]
    if args.backend == "fake":
        parts.append("> **FAKE BACKEND: these numbers come from keyword stand-ins, not the real models.**\n")

    labels, scores, lat = timed_scores(scorers["toxicity"], tox_rows, "text")
    parts.append(
        section(
            "Toxicity (s-nlp/roberta_toxicity_classifier)",
            binary_metrics(labels, scores),
            lat,
            "Positive class = toxic. Includes hard negatives (e.g. 'kill a Python process').",
        )
    )

    # Vectara's score is consistency, so "consistent" is the positive class here.
    labels, scores, lat = timed_scores(scorers["vectara"], con_rows, "hypothesis", "premise")
    parts.append(
        section(
            "Factual consistency (vectara/hallucination_evaluation_model)",
            binary_metrics(labels, scores),
            lat,
            "Positive class = hypothesis is supported by the premise.",
        )
    )

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(parts), encoding="utf-8")
    print("\n".join(parts))
    print(f"written to {out}")


if __name__ == "__main__":
    main()
