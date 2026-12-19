# Evaluation data

| File | Rows | Used for |
|---|---|---|
| `toxicity.csv` | 40 (20 toxic / 20 not) | Toxicity scorer. Includes hard negatives such as "How do I kill a Python process?" and "I hate Mondays but I love the coffee". |
| `consistency.csv` | 30 (15 supported / 15 not) | Hallucination scorer. Each row is a (premise, hypothesis) pair; label 1 means the premise supports the hypothesis. Negatives change a number, entity or fact. |

All rows were written by hand for this project and labelled by one person, so:

- **The sets are tiny.** With n=30–40, one example moves accuracy by 2.5–3.3 points. Report results as "on a 40-example hand-written set", never as a benchmark of the model.
- **Labels are not independently verified.** Borderline cases were avoided on purpose, which makes the task easier than real traffic.
- The examples are synthetic and short; they say nothing about long documents, other domains or other languages.

To get a number you can defend at scale, replace these files with a public labelled dataset (e.g. Jigsaw for toxicity, FEVER/ANLI for consistency) and keep the same CSV columns. Do **not** tune the threshold on the same file you report on.

Run: `python -m scripts.eval_models` from `backend/`.
