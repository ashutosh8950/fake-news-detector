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
FLAGGED_IDS = {"0.0", "2.0", "4.0", "5.0", "8.0"}
URLS = {
    "ISOT": "NOT FOUND: local provenance does not authenticate the upstream release",
    "polsci_fake_news": "https://huggingface.co/datasets/polsci/fake-news",
    "realfakenews": "https://huggingface.co/datasets/fauxNeuz/RealFakeNews",
    "fake_news_formated": "https://huggingface.co/datasets/magnea/fake-news-formated",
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
        frame["title"] = frame["title"].fillna("").astype(str)
        frame["text"] = frame["text"].fillna("").astype(str)
        return frame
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


def preprocess_batch(frame: pd.DataFrame) -> list[str]:
    from preprocessor import clean_text, nlp

    cleaned = [
        clean_text(f"{t} {t} {t} {b}") for t, b in frame[["title", "text"]].itertuples(index=False)
    ]
    return [
        " ".join(tok.lemma_ for tok in doc if not tok.is_stop and len(tok.text) > 2)
        for doc in nlp.pipe(cleaned, batch_size=500)
    ]


def score(frame: pd.DataFrame, loaded: Any) -> dict[str, Any]:
    from artifact_contract import validate_probability_contract

    probs = []
    for start in range(0, len(frame), 500):
        batch = frame.iloc[start : start + 500]
        matrix = loaded.vectorizer.transform(preprocess_batch(batch))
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


def evaluate(
    data_root: Path, external_root: Path, models_dir: Path, report: Path, output: Path
) -> list[dict[str, Any]]:
    isot = load("ISOT", data_root, external_root)
    loaded = model(models_dir, report)
    rows = []
    for name in URLS:
        frame, stats = filtered(name, data_root, external_root, isot)
        for source, group in frame.groupby("source", dropna=False):
            rows.append(
                {
                    "dataset": name,
                    "source": str(source),
                    **stats,
                    **score(group.reset_index(drop=True), loaded),
                }
            )
    output.mkdir(parents=True, exist_ok=True)
    (output / "results.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return rows


def result_markdown(rows: list[dict[str, Any]], output: Path) -> None:
    lines = [
        "# Phase C1 Cross-Source Evaluation",
        "",
        "The production ensemble is fixed; no retraining occurs. Exact and Phase B 5-word MinHash/Jaccard near duplicates of ISOT are removed before scoring.",
        "",
        "Reproduction: `python experiments/phase_c/eval_harness.py --prepare --evaluate --external-root experiments/phase_b/external`",
        "",
        "| Dataset | Source | Rows | Accuracy | Balanced accuracy | ROC-AUC | Confidence < 0.6 | Exact removed | Near removed |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        auc = "NOT FOUND" if row["roc_auc"] is None else f"{row['roc_auc']:.4f}"
        lines.append(
            f"| {row['dataset']} | {row['source']} | {row['rows']} | {row['accuracy']:.4f} | {row['balanced_accuracy']:.4f} | {auc} | {row['low_confidence_fraction']:.4f} | {row['exact_removed']} | {row['near_removed']} |"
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
    args = parser.parse_args()
    if not (args.prepare or args.evaluate):
        parser.error("select --prepare and/or --evaluate")
    if args.prepare:
        datasheets(args.data_root, args.external_root, args.output)
    if args.evaluate:
        result_markdown(
            evaluate(
                args.data_root,
                args.external_root,
                args.models_dir,
                args.calibration_report,
                args.output,
            ),
            args.output,
        )


if __name__ == "__main__":
    main()
