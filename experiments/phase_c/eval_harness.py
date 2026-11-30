"""Fixed-model Phase C1 cross-source evaluation and dataset documentation."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, balanced_accuracy_score, roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
PHASE_B = ROOT / "experiments" / "phase_b"
OUT = ROOT / "experiments" / "phase_c"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
SEED = 42
GROUP_CAP = 3000
FLAGGED_IDS = {"0.0", "2.0", "4.0", "5.0", "8.0"}
URLS = {
    "ISOT": "NOT FOUND: local provenance does not authenticate the upstream release",
    "polsci_fake_news": "https://huggingface.co/datasets/polsci/fake-news",
    "realfakenews": "https://huggingface.co/datasets/fauxNeuz/RealFakeNews",
    "fake_news_formated": "https://huggingface.co/datasets/magnea/fake-news-formated",
    "indian_set": "LOCAL ONLY: experiments/phase_c/indian_set/indian_set.csv",
}
OVERLAP = {
    "ISOT": (0, 0),
    "polsci_fake_news": (0, 0),
    "realfakenews": (25734, 31),
    "fake_news_formated": (46320, 228),
}


def e6_tools():
    """Reuse Phase B's exact normalization, quality, and MinHash implementation."""
    sys.path.insert(0, str(PHASE_B)) if str(PHASE_B) not in sys.path else None
    from run_e6_external import (  # type: ignore[import-not-found]
        build_minhash_index,
        is_english,
        normalize_body,
        overlap_filter,
        quality_filter,
    )

    return build_minhash_index, is_english, normalize_body, overlap_filter, quality_filter


def required(path: Path) -> Path:
    if not path.exists():
        raise FileNotFoundError(f"Missing local input {path}; no downloads are performed.")
    return path


def load(name: str, data_root: Path, external_root: Path) -> pd.DataFrame:
    if name == "ISOT":
        fake, real = (
            pd.read_csv(required(data_root / "Fake.csv")),
            pd.read_csv(required(data_root / "True.csv")),
        )
        fake["label"], real["label"] = 0, 1
        frame = pd.concat([fake, real], ignore_index=True)
        frame["source"] = "ISOT"
        frame["row_id"] = [f"fake:{i}" for i in range(len(fake))] + [
            f"true:{i}" for i in range(len(real))
        ]
        frame["title"] = frame["title"].fillna("").astype(str)
        frame["text"] = frame["text"].fillna("").astype(str)
        return frame
    if name == "indian_set":
        raw = pd.read_csv(required(OUT / "indian_set" / "indian_set.csv"), keep_default_na=False)
        labels = raw["label"].map({"false_claim": 0, "real": 1})
        notes = raw["notes"].astype(str)
        groups = notes.str.extract(r"\[group:([^\]]+)\]", expand=False).fillna("unmarked")
        return (
            pd.DataFrame(
                {
                    "title": "",
                    "text": raw["text"].astype(str),
                    "label": labels,
                    "source": raw["source_name"].astype(str),
                    "group": groups,
                }
            )
            .dropna(subset=["label"])
            .assign(label=lambda x: x.label.astype(int))
        )
    raw = pd.read_parquet(required(external_root / f"{name}.parquet"))
    if name == "polsci_fake_news":
        frame = pd.DataFrame(
            {
                "title": "",
                "text": raw.text.fillna(""),
                "label": raw.label.map({1: 0, 0: 1}),
                "source": name,
            }
        )
    elif name == "realfakenews":
        labels = raw.label.astype(str).str.lower()
        frame = pd.DataFrame(
            {
                "title": "",
                "text": raw.text.fillna(""),
                "label": labels.map({"fake": 1, "false": 1, "0": 1, "real": 0, "true": 0, "1": 0}),
                "source": name,
            }
        )
    else:
        labels, ids = raw.classification.astype(str).str.lower(), raw.dataset_id.astype(str)
        frame = pd.DataFrame(
            {
                "title": raw.title.fillna(""),
                "text": raw.content.fillna(""),
                "label": labels.map({"fake": 0, "false": 0, "0": 0, "real": 1, "true": 1, "1": 1}),
                "dataset_id": ids,
                "source": name + ":" + ids,
            }
        )
        frame = frame.loc[~ids.isin(FLAGGED_IDS)]
    return frame.dropna(subset=["label"]).assign(
        title=lambda x: x.title.astype(str),
        text=lambda x: x.text.astype(str),
        label=lambda x: x.label.astype(int),
    )


def filtered(
    name: str, data_root: Path, external_root: Path, isot: pd.DataFrame
) -> tuple[pd.DataFrame, dict[str, int]]:
    build_index, _, normalize, overlap_filter, quality = e6_tools()
    frame = load(name, data_root, external_root)
    if name == "indian_set":
        return frame, {
            "input": len(frame),
            "exact_removed": 0,
            "near_removed": 0,
            "rows_after": len(frame),
        }
    if name == "ISOT":
        return frame, {
            "input": len(frame),
            "exact_removed": 0,
            "near_removed": 0,
            "rows_after": len(frame),
        }
    frame, quality_stats = quality(frame)
    exact = set(isot.text.map(normalize))
    frame, removed = overlap_filter(frame, exact, build_index(isot.text.tolist()))
    stats = {
        "input": quality_stats["input"],
        "exact_removed": removed["exact_body_matches_removed"],
        "near_removed": removed["near_duplicate_matches_removed"],
        "rows_after": len(frame),
    }
    return frame, stats


def samples(name: str, frame: pd.DataFrame, folder: Path) -> Path:
    parts = [
        frame.loc[frame.label == label].sample(
            min(20, int((frame.label == label).sum())), random_state=SEED
        )
        for label in sorted(frame.label.unique())
    ]
    path = folder / f"{name.lower()}_samples.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.concat(parts).to_csv(path, index=False)
    return path


def datasheets(data_root: Path, external_root: Path, output: Path) -> None:
    isot = load("ISOT", data_root, external_root)
    folder = output / "datasheets"
    folder.mkdir(parents=True, exist_ok=True)
    for name, url in URLS.items():
        frame = isot if name == "ISOT" else load(name, data_root, external_root)
        date_range = "NOT FOUND"
        if "date" in frame:
            dates = pd.to_datetime(frame.date, errors="coerce")
            if dates.notna().any():
                date_range = f"{dates.min().date()} to {dates.max().date()}"
        exact, near = OVERLAP[name]
        sample = samples(name, frame, folder / "samples")
        text = f"""# {name}

- Source URL: {url}
- License: UNVERIFIED
- Label type: per-article binary label; ISOT Fake.csv=0 and True.csv=1.
- Language: English for ISOT/polsci/RealFakeNews after Phase B filtering; fake_news_formated mixed/NOT VERIFIED.
- Date range: {date_range}
- Local row count: {len(frame)}
- Source column: {"source" if "source" in frame else "NOT FOUND; evaluated as one group"}
- Known ISOT overlap removed in Phase B: exact={exact}, near-duplicate={near}
- Samples: `{sample.relative_to(output.parent).as_posix()}` (20 per available label, seed 42)

License and upstream provenance were not independently verified offline; UNVERIFIED is intentional.
"""
        (folder / f"{name.lower()}.md").write_text(text, encoding="utf-8")


def model(models_dir: Path, report: Path):
    import predictor as module

    module.MODELS_DIR, module.PHASE2_REPORT_PATH = str(models_dir), str(report)
    loaded = module.FakeNewsPredictor()
    loaded.load()
    return loaded


def light_preprocess_batch(frame: pd.DataFrame) -> list[str]:
    """Reuse Phase B's production cleaning/stopword path without spaCy."""
    if str(PHASE_B) not in sys.path:
        sys.path.insert(0, str(PHASE_B))
    from common import preprocess_rows  # type: ignore[import-not-found]

    return preprocess_rows(frame.reset_index(drop=True), light=True)


def preprocess_batch(frame: pd.DataFrame, light: bool = True) -> list[str]:
    if not light:
        from preprocessor import clean_text, nlp

        cleaned = [
            clean_text(f"{title} {title} {title} {text}")
            for title, text in frame[["title", "text"]].itertuples(index=False)
        ]
        return [
            " ".join(token.lemma_ for token in doc if not token.is_stop and len(token.text) > 2)
            for doc in nlp.pipe(cleaned, batch_size=500, n_process=1)
        ]
    if str(PHASE_B) not in sys.path:
        sys.path.insert(0, str(PHASE_B))
    from common import preprocess_rows  # type: ignore[import-not-found]

    return preprocess_rows(frame.reset_index(drop=True), light=light)


def score(frame: pd.DataFrame, loaded: Any, light: bool = True) -> dict[str, Any]:
    from artifact_contract import validate_probability_contract

    probs = []
    for start in range(0, len(frame), 500):
        batch = frame.iloc[start : start + 500]
        matrix = loaded.vectorizer.transform(preprocess_batch(batch, light=light))
        model_probabilities = []
        for estimator in loaded.models.values():
            real_index = validate_probability_contract(estimator)
            model_probabilities.append(
                np.asarray(estimator.predict_proba(matrix), dtype=float)[:, real_index]
            )
        probs.extend(np.mean(model_probabilities, axis=0).tolist())
    truth, probability = frame.label.to_numpy(dtype=int), np.asarray(probs)
    prediction = (probability >= 0.5).astype(int)
    return {
        "rows": len(frame),
        "accuracy": float(accuracy_score(truth, prediction)),
        "balanced_accuracy": float(balanced_accuracy_score(truth, prediction)),
        "roc_auc": float(roc_auc_score(truth, probability)) if len(np.unique(truth)) == 2 else None,
        "low_confidence_fraction": float(np.mean(np.maximum(probability, 1 - probability) < 0.6)),
    }


def cap_groups(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    counts = {str(key): int(len(group)) for key, group in frame.groupby(["source", "label"])}
    parts = [
        group.sample(min(len(group), GROUP_CAP), random_state=SEED)
        for _, group in frame.groupby(["source", "label"])
    ]
    return (pd.concat(parts, ignore_index=True) if parts else frame), counts


def light_spacy_check(isot: pd.DataFrame, loaded: Any, output: Path) -> dict[str, Any]:
    sample = isot.sample(min(2000, len(isot)), random_state=SEED).reset_index(drop=True)
    spacy_result = score(sample, loaded, light=False)
    light_result = score(sample, loaded, light=True)
    result = {
        "rows": len(sample),
        "seed": SEED,
        "spacy_accuracy": spacy_result["accuracy"],
        "light_accuracy": light_result["accuracy"],
        "absolute_difference_points": round(
            abs(spacy_result["accuracy"] - light_result["accuracy"]) * 100, 4
        ),
        "within_one_percentage_point": abs(spacy_result["accuracy"] - light_result["accuracy"])
        <= 0.01,
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "light_spacy_check.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    return result


def evaluate_dataset(
    name: str,
    data_root: Path,
    external_root: Path,
    models_dir: Path,
    report: Path,
    output: Path,
    force: bool = False,
) -> dict[str, Any]:
    result_path = output / "results" / f"{name.lower()}.json"
    if result_path.exists() and not force:
        return json.loads(result_path.read_text(encoding="utf-8"))
    isot = load("ISOT", data_root, external_root)
    loaded = model(models_dir, report)
    check_path = output / "light_spacy_check.json"
    check = (
        json.loads(check_path.read_text(encoding="utf-8"))
        if check_path.exists() and not force
        else light_spacy_check(isot, loaded, output)
    )
    frame, stats = filtered(name, data_root, external_root, isot)
    capped, pre_cap_counts = cap_groups(frame)
    groups = []
    for source, group in capped.groupby("source", dropna=False):
        row = {
            "dataset": name,
            "source": str(source),
            **score(group.reset_index(drop=True), loaded),
        }
        if "group" in group:
            row["group_metrics"] = {
                str(group_name): score(part.reset_index(drop=True), loaded)
                for group_name, part in group.groupby("group", dropna=False)
            }
        groups.append(row)
    result = {
        "dataset": name,
        "status": "OK",
        "cap_per_source_label": GROUP_CAP,
        "pre_cap_counts": pre_cap_counts,
        "filter_stats": stats,
        "light_spacy_check": check,
        "groups": groups,
    }
    output.mkdir(parents=True, exist_ok=True)
    result_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def result_markdown(results: list[dict[str, Any]], output: Path) -> None:
    lines = [
        "# Phase C1 Cross-Source Evaluation",
        "",
        "The production ensemble is fixed; no retraining occurs. Exact and Phase B 5-word MinHash/Jaccard near duplicates of ISOT are removed before scoring.",
        "",
        "Each dataset is capped at 3,000 rows per (source, label) group, sampled with seed 42. The light-vs-spaCy check uses a fixed 2,000-row ISOT sample.",
        "",
        "Light-vs-spaCy check: "
        + json.dumps(
            next(
                (
                    result["light_spacy_check"]
                    for result in results
                    if "light_spacy_check" in result
                ),
                {"status": "NOT FOUND"},
            )
        ),
        "",
    ]
    for result in results:
        lines.extend(
            [
                f"## {result['dataset']}",
                "",
                f"Status: `{result.get('status', 'NOT FOUND')}`",
                f"Filter stats: `{json.dumps(result.get('filter_stats', {}), sort_keys=True)}`",
                f"Reason: `{result.get('reason', '')}`",
                f"Pre-cap counts: `{json.dumps(result.get('pre_cap_counts', {}), sort_keys=True)}`",
                "",
                "| Source | Rows | Accuracy | Balanced accuracy | ROC-AUC | Confidence < 0.6 |",
                "|---|---:|---:|---:|---:|---:|",
            ]
        )
        for row in result.get("groups", []):
            auc = "NOT FOUND" if row["roc_auc"] is None else f"{row['roc_auc']:.4f}"
            lines.append(
                f"| {row['source']} | {row['rows']} | {row['accuracy']:.4f} | {row['balanced_accuracy']:.4f} | {auc} | {row['low_confidence_fraction']:.4f} |"
            )
            for group_name, metrics in row.get("group_metrics", {}).items():
                group_auc = (
                    "NOT FOUND" if metrics["roc_auc"] is None else f"{metrics['roc_auc']:.4f}"
                )
                lines.append(
                    f"| ↳ group:{group_name} | {metrics['rows']} | {metrics['accuracy']:.4f} | {metrics['balanced_accuracy']:.4f} | {group_auc} | {metrics['low_confidence_fraction']:.4f} |"
                )
        lines.extend(
            [
                "",
                f"Reproduce: `python experiments/phase_c/eval_harness.py --evaluate --dataset {result['dataset']} --external-root experiments/phase_b/external`",
                "",
            ]
        )
    (output / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", type=Path, default=ROOT / "data")
    parser.add_argument("--external-root", type=Path, default=ROOT / "experiments/phase_b/external")
    parser.add_argument("--models-dir", type=Path, default=ROOT / "models/calibrated")
    parser.add_argument(
        "--calibration-report",
        type=Path,
        default=ROOT / "evaluation_results/phase2_calibration_report.json",
    )
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--evaluate", action="store_true")
    parser.add_argument("--dataset", choices=list(URLS), help="Evaluate one dataset only")
    parser.add_argument("--force", action="store_true", help="Recompute existing result JSON")
    args = parser.parse_args()
    if not (args.prepare or args.evaluate):
        parser.error("select --prepare and/or --evaluate")
    if args.prepare:
        datasheets(args.data_root, args.external_root, args.output)
    if args.evaluate:
        names = [args.dataset] if args.dataset else list(URLS)
        for name in names:
            if (
                name == "indian_set"
                and not (args.output / "indian_set" / "indian_set.csv").exists()
            ):
                result_path = args.output / "results" / "indian_set.json"
                result_path.parent.mkdir(parents=True, exist_ok=True)
                result_path.write_text(
                    json.dumps(
                        {
                            "dataset": name,
                            "status": "NOT FOUND",
                            "reason": "Local indian_set.csv is absent; no download is attempted.",
                            "groups": [],
                        },
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )
                print(
                    "SKIP indian_set: local experiments/phase_c/indian_set/indian_set.csv is absent"
                )
            else:
                evaluate_dataset(
                    name,
                    args.data_root,
                    args.external_root,
                    args.models_dir,
                    args.calibration_report,
                    args.output,
                    args.force,
                )
        all_results = []
        for path in sorted((args.output / "results").glob("*.json")):
            all_results.append(json.loads(path.read_text(encoding="utf-8")))
        result_markdown(all_results, args.output)


if __name__ == "__main__":
    main()
