"""Measure production probability movement after source-style marker perturbations."""

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Callable

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from artifact_contract import extract_real_probability  # noqa: E402
from predictor import predictor  # noqa: E402
from preprocessor import preprocess  # noqa: E402

REUTERS_PREFIX = "WASHINGTON (Reuters) - "
NEUTRAL_PREFIX = "SAMPLETOWN (Ledger) -- "
FEATURED_SUFFIX = " Featured image via Getty Images"
NEUTRAL_SUFFIX = " Neutral publisher metadata text"
BOOTSTRAP_RESAMPLES = 1000
BOOTSTRAP_SEED = 42
GROUPS = ("false_claim", "real_news", "real_rated_true")

assert len(REUTERS_PREFIX) == len(NEUTRAL_PREFIX)
assert len(FEATURED_SUFFIX) == len(NEUTRAL_SUFFIX)


def subgroup_for_row(row: dict[str, str]) -> str:
    if row["label"] == "false_claim":
        return "false_claim"
    if row.get("notes", "").strip().casefold() == "rated true":
        return "real_rated_true"
    if row.get("notes", "").strip().casefold().startswith("news excerpt"):
        return "real_news"
    return "real_other"


def bootstrap_ci(values: list[float], statistic: Callable[[np.ndarray], float]) -> list[float] | None:
    if not values:
        return None
    data = np.asarray(values, dtype=float)
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    sample_indices = rng.integers(0, len(data), size=(BOOTSTRAP_RESAMPLES, len(data)))
    estimates = np.asarray([statistic(data[indexes]) for indexes in sample_indices])
    return [float(np.percentile(estimates, 2.5)), float(np.percentile(estimates, 97.5))]


def mean_delta(values: list[float]) -> dict[str, Any]:
    return {
        "mean_change": float(np.mean(values)) if values else None,
        "bootstrap_95_ci": bootstrap_ci(values, np.mean),
    }


def flip_share(flips: list[bool]) -> dict[str, Any]:
    numeric = [float(value) for value in flips]
    return {
        "share": float(np.mean(numeric)) if numeric else None,
        "bootstrap_95_ci": bootstrap_ci(numeric, np.mean),
    }


def compare(rows: list[dict[str, Any]], prefix: str, probability_key: str) -> dict[str, Any]:
    deltas = [row[f"{probability_key}_{prefix}"] - row[f"{probability_key}_original"] for row in rows]
    flips = [
        (row[f"{probability_key}_{prefix}"] >= 0.5)
        != (row[f"{probability_key}_original"] >= 0.5)
        for row in rows
    ]
    return {"probability": mean_delta(deltas), "predicted_label_flip": flip_share(flips)}


def summarize_group(rows: list[dict[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {"n": len(rows), "prefix": {}, "suffix": None}
    for variant in ("reuters", "neutral"):
        result["prefix"][f"{variant}_vs_original"] = {
            "ensemble": compare(rows, variant, "ensemble"),
            "logistic_regression": compare(rows, variant, "lr"),
        }
    if rows and rows[0].get("has_suffix"):
        result["suffix"] = {}
        for variant in ("featured", "neutral_suffix"):
            result["suffix"][f"{variant}_vs_original"] = {
                "ensemble": compare(rows, variant, "ensemble"),
                "logistic_regression": compare(rows, variant, "lr"),
            }
    return result


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "status": "OK",
        "bootstrap_resamples": BOOTSTRAP_RESAMPLES,
        "bootstrap_seed": BOOTSTRAP_SEED,
        "groups": {
            group: summarize_group([row for row in rows if row["subgroup"] == group])
            for group in GROUPS
        },
    }


def evaluate_rows(
    rows: list[dict[str, str]],
    predict: Callable[[str], dict[str, float]],
) -> list[dict[str, Any]]:
    evaluated = []
    for row in rows:
        subgroup = subgroup_for_row(row)
        variants = {
            "original": row["text"],
            "reuters": REUTERS_PREFIX + row["text"],
            "neutral": NEUTRAL_PREFIX + row["text"],
        }
        if row["label"] == "real":
            variants["featured"] = row["text"] + FEATURED_SUFFIX
            variants["neutral_suffix"] = row["text"] + NEUTRAL_SUFFIX
        probabilities = {name: predict(text) for name, text in variants.items()}
        item: dict[str, Any] = {"id": row["id"], "label": row["label"], "subgroup": subgroup}
        for name, result in probabilities.items():
            item[f"ensemble_{name}"] = result["ensemble"]
            item[f"lr_{name}"] = result["lr"]
        item["has_suffix"] = row["label"] == "real"
        evaluated.append(item)
    return evaluated


def predict_direct(text: str) -> dict[str, float]:
    if not predictor.loaded:
        predictor.load()
    if predictor.vectorizer is None:
        raise RuntimeError("Production vectorizer is unavailable")
    vectorized = predictor.vectorizer.transform([preprocess("", text)])
    probabilities = {
        key: extract_real_probability(model, vectorized)
        for key, model in predictor.models.items()
    }
    return {"ensemble": float(np.mean(list(probabilities.values()))), "lr": float(probabilities["lr"])}


def load_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_local_rows(path: Path, rows: list[dict[str, Any]]) -> None:
    fields = [
        "id",
        "label",
        "subgroup",
        "ensemble_original",
        "ensemble_reuters",
        "ensemble_neutral",
        "lr_original",
        "lr_reuters",
        "lr_neutral",
        "ensemble_featured",
        "ensemble_neutral_suffix",
        "lr_featured",
        "lr_neutral_suffix",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_results(path: Path, result: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


def write_report(path: Path, result: dict[str, Any]) -> None:
    def formatted(metric: dict[str, Any]) -> str:
        if metric["mean_change"] is None:
            return "NOT FOUND"
        return f"{metric['mean_change']:.6f} ({metric['bootstrap_95_ci']})"

    def formatted_flip(metric: dict[str, Any]) -> str:
        if metric["share"] is None:
            return "NOT FOUND"
        return f"{metric['share']:.6f} ({metric['bootstrap_95_ci']})"

    lines = [
        "# E2 dateline shortcut test",
        "",
        "This is a model-weakness test, not a fact-check. The production artifacts were used directly; no retraining occurred.",
        "The Reuters prefix and the neutral prefix have equal length. The suffix and neutral suffix also have equal length.",
        "The difference between the Reuters-prefix result and the neutral-control result is the evidence of a source-style shortcut; the neutral control measures generic prefix perturbation.",
        "",
        "All intervals below are percentile bootstrap 95% CIs from 1,000 resamples with seed 42. `mean_change` is variant real-probability minus original real-probability; label flips use the 0.5 real-probability threshold.",
        "",
        "| subgroup | n | model | Reuters prefix mean Δ (CI) | Neutral prefix mean Δ (CI) | Reuters flip share (CI) | Neutral flip share (CI) |",
        "|---|---:|---|---:|---:|---:|---:|",
    ]
    for group, data in result["groups"].items():
        for model, label in (("ensemble", "ensemble"), ("logistic_regression", "LR")):
            reuters = data["prefix"]["reuters_vs_original"][model]
            neutral = data["prefix"]["neutral_vs_original"][model]
            lines.append(
                f"| {group} | {data['n']} | {label} | {formatted(reuters['probability'])} | "
                f"{formatted(neutral['probability'])} | {formatted_flip(reuters['predicted_label_flip'])} | "
                f"{formatted_flip(neutral['predicted_label_flip'])} |"
            )
    lines.extend(
        [
            "",
            "## Real-row suffix test",
            "",
            "The suffix comparison is evaluated only for real rows. It uses the same report format; `featured` is `Featured image via Getty Images` and `neutral_suffix` is the equal-length neutral control.",
            "",
            "| subgroup | n | model | Featured suffix mean Δ (CI) | Neutral suffix mean Δ (CI) | Featured flip share (CI) | Neutral flip share (CI) |",
            "|---|---:|---|---:|---:|---:|---:|",
        ]
    )
    for group, data in result["groups"].items():
        if not data["suffix"]:
            continue
        for model, label in (("ensemble", "ensemble"), ("logistic_regression", "LR")):
            featured = data["suffix"]["featured_vs_original"][model]
            neutral = data["suffix"]["neutral_suffix_vs_original"][model]
            lines.append(
                f"| {group} | {data['n']} | {label} | {formatted(featured['probability'])} | "
                f"{formatted(neutral['probability'])} | {formatted_flip(featured['predicted_label_flip'])} | "
                f"{formatted_flip(neutral['predicted_label_flip'])} |"
            )
    lines.extend(
        [
            "",
            "The complete machine-readable aggregate is in `results/shortcut_test.json`.",
            "",
            "These measurements show sensitivity of the learned style score to inserted source/format markers. They do not show whether any claim is true or false.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=ROOT / "experiments/phase_c/indian_set/indian_set.csv")
    parser.add_argument("--local-output", type=Path, default=ROOT / "experiments/phase_e2/local_rows.csv")
    parser.add_argument("--results", type=Path, default=ROOT / "experiments/phase_e2/results/shortcut_test.json")
    parser.add_argument("--report", type=Path, default=ROOT / "experiments/phase_e2/RESULTS.md")
    args = parser.parse_args()
    evaluated = evaluate_rows(load_rows(args.input), predict_direct)
    result = summarize(evaluated)
    write_local_rows(args.local_output, evaluated)
    write_results(args.results, result)
    write_report(args.report, result)
    print(f"Processed {sum(group['n'] for group in result['groups'].values())} rows; aggregates written.")


if __name__ == "__main__":
    main()
