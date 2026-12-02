"""Fixed-model Phase C1 cross-source evaluation and dataset documentation."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import RepeatedStratifiedKFold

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
                    "notes": raw["notes"].astype(str),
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


def bootstrap_ci(
    y_true: np.ndarray,
    predictions: np.ndarray,
    probabilities: np.ndarray,
    metric: str,
    seed: int = SEED,
    resamples: int = 1000,
) -> list[float] | None:
    """Return a percentile bootstrap CI without retaining any input text."""
    rng = np.random.default_rng(seed)
    samples = rng.integers(0, len(y_true), size=(resamples, len(y_true)))
    sampled_y = y_true[samples]
    sampled_predictions = predictions[samples]
    true_fake = sampled_y == 0
    true_real = sampled_y == 1
    predicted_fake = sampled_predictions == 0
    predicted_real = sampled_predictions == 1
    true_negatives = (true_fake & predicted_fake).sum(axis=1)
    false_positives = (true_fake & predicted_real).sum(axis=1)
    false_negatives = (true_real & predicted_fake).sum(axis=1)
    true_positives = (true_real & predicted_real).sum(axis=1)
    fake_denominator = true_negatives + false_positives
    real_denominator = true_positives + false_negatives
    fake_recall = np.divide(true_negatives, fake_denominator, out=np.zeros(resamples), where=fake_denominator != 0)
    real_recall = np.divide(true_positives, real_denominator, out=np.zeros(resamples), where=real_denominator != 0)
    if metric == "balanced_accuracy":
        values = (fake_recall + real_recall) / 2
        only_fake = real_denominator == 0
        only_real = fake_denominator == 0
        values[only_fake] = fake_recall[only_fake]
        values[only_real] = real_recall[only_real]
    elif metric == "recall_fake":
        values = fake_recall
    elif metric == "recall_real":
        values = real_recall
    elif metric == "roc_auc":
        values = np.asarray(
            [
                roc_auc_score(y_true[indexes], probabilities[indexes])
                for indexes in samples
                if len(np.unique(y_true[indexes])) == 2
            ],
            dtype=float,
        )
    else:
        raise ValueError(f"Unknown bootstrap metric: {metric}")
    if len(values) == 0:
        return None
    return [float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))]


def prediction_metrics(
    y_true: np.ndarray,
    probabilities: np.ndarray,
    threshold: float = 0.5,
    seed: int = SEED,
) -> dict[str, Any]:
    predictions = (probabilities >= threshold).astype(int)
    matrix = confusion_matrix(y_true, predictions, labels=[0, 1])
    if len(np.unique(y_true)) < 2:
        balanced = recall_score(y_true, predictions, pos_label=int(y_true[0]), zero_division=0)
    else:
        balanced = balanced_accuracy_score(y_true, predictions)
    result: dict[str, Any] = {
        "rows": int(len(y_true)),
        "balanced_accuracy": float(balanced),
        "roc_auc": (
            float(roc_auc_score(y_true, probabilities))
            if len(np.unique(y_true)) == 2
            else None
        ),
        "per_class_recall": {
            "false_claim": float(recall_score(y_true, predictions, pos_label=0, zero_division=0)),
            "real": float(recall_score(y_true, predictions, pos_label=1, zero_division=0)),
        },
        "confusion_matrix": matrix.tolist(),
        "decision_threshold": threshold,
        "bootstrap": {
            "resamples": 1000,
            "seed": seed,
            "confidence_level": 0.95,
            "balanced_accuracy_ci": bootstrap_ci(
                y_true, predictions, probabilities, "balanced_accuracy", seed
            ),
            "roc_auc_ci": bootstrap_ci(y_true, predictions, probabilities, "roc_auc", seed),
            "per_class_recall_ci": {
                "false_claim": bootstrap_ci(
                    y_true, predictions, probabilities, "recall_fake", seed
                ),
                "real": bootstrap_ci(y_true, predictions, probabilities, "recall_real", seed),
            },
            "confusion_matrix_ci": [],
        },
    }
    rng = np.random.default_rng(seed)
    samples = rng.integers(0, len(y_true), size=(1000, len(y_true)))
    sampled_y = y_true[samples]
    sampled_predictions = predictions[samples]
    matrix_counts = np.asarray(
        [
            [
                ((sampled_y == 0) & (sampled_predictions == 0)).sum(axis=1),
                ((sampled_y == 0) & (sampled_predictions == 1)).sum(axis=1),
            ],
            [
                ((sampled_y == 1) & (sampled_predictions == 0)).sum(axis=1),
                ((sampled_y == 1) & (sampled_predictions == 1)).sum(axis=1),
            ],
        ]
    ).transpose(2, 0, 1)
    result["bootstrap"]["confusion_matrix_ci"] = [
        [
            [float(np.percentile(matrix_counts[:, row, col], 2.5)), float(np.percentile(matrix_counts[:, row, col], 97.5))]
            for col in range(2)
        ]
        for row in range(2)
    ]
    return result


def production_probabilities(frame: pd.DataFrame, loaded: Any) -> dict[str, np.ndarray]:
    """Vectorize the complete Indian set once and score all production models."""
    from artifact_contract import validate_probability_contract

    features = loaded.vectorizer.transform(preprocess_batch(frame, light=True))
    probabilities: dict[str, np.ndarray] = {}
    for key, estimator in loaded.models.items():
        real_index = validate_probability_contract(estimator)
        probabilities[key] = np.asarray(estimator.predict_proba(features), dtype=float)[:, real_index]
    probabilities["ensemble"] = np.vstack(list(probabilities.values())).mean(axis=0)
    return probabilities


def repeated_cv_control(
    texts: list[str], labels: np.ndarray, length_only: bool
) -> dict[str, Any]:
    splitter = RepeatedStratifiedKFold(n_splits=5, n_repeats=5, random_state=SEED)
    fold_scores: list[float] = []
    values = np.asarray([[len(text.split())] for text in texts], dtype=float) if length_only else None
    for train_indices, test_indices in splitter.split(texts, labels):
        if length_only:
            assert values is not None
            train_features, test_features = values[train_indices], values[test_indices]
        else:
            from sklearn.feature_extraction.text import TfidfVectorizer

            vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=1, sublinear_tf=True)
            train_features = vectorizer.fit_transform([texts[index] for index in train_indices])
            test_features = vectorizer.transform([texts[index] for index in test_indices])
        model = LogisticRegression(max_iter=1000, random_state=SEED)
        model.fit(train_features, labels[train_indices])
        fold_scores.append(
            float(
                balanced_accuracy_score(
                    labels[test_indices], model.predict(test_features)
                )
            )
        )
    rng = np.random.default_rng(SEED)
    scores = np.asarray(fold_scores)
    bootstrap_scores = [
        float(np.mean(scores[rng.choice(len(scores), size=len(scores), replace=True)]))
        for _ in range(1000)
    ]
    return {
        "balanced_accuracy": float(scores.mean()),
        "balanced_accuracy_ci": [
            float(np.percentile(bootstrap_scores, 2.5)),
            float(np.percentile(bootstrap_scores, 97.5)),
        ],
        "folds": len(fold_scores),
        "n_repeats": 5,
        "seed": SEED,
        "interpretation": "set-quirk control, not a production-model result",
    }


def evaluate_indian_set(
    data_root: Path, models_dir: Path, report: Path, output: Path, force: bool = False
) -> dict[str, Any]:
    result_path = output / "results" / "indian_set.json"
    if result_path.exists() and not force:
        return json.loads(result_path.read_text(encoding="utf-8"))
    frame = load("indian_set", data_root, output)
    loaded = model(models_dir, report)
    labels = frame.label.to_numpy(dtype=int)
    probabilities = production_probabilities(frame, loaded)
    metrics = {
        key: prediction_metrics(labels, values)
        for key, values in probabilities.items()
    }
    notes = frame.get("notes", pd.Series([""] * len(frame))).astype(str)
    groups = {
        "false_claim": labels == 0,
        "real_news_notes_empty": (labels == 1) & (notes == ""),
        "rated_true": (labels == 1) & notes.str.casefold().eq("rated true").to_numpy(),
        "other_real_notes": (labels == 1)
        & ~notes.str.casefold().eq("rated true").to_numpy()
        & (notes != "").to_numpy(),
        "factchecker_clean_comparison": (labels == 0)
        | ((labels == 1) & notes.str.casefold().eq("rated true").to_numpy()),
    }
    breakdowns: dict[str, Any] = {}
    for name, mask in groups.items():
        breakdowns[name] = {
            "rows": int(mask.sum()),
            "metrics": {
                key: prediction_metrics(labels[mask], values[mask])
                if mask.sum() > 0
                else {"status": "NOT FOUND", "reason": "no rows match this definition"}
                for key, values in probabilities.items()
            },
        }
    texts = light_preprocess_batch(frame)
    controls = {
        "length_only_logistic_regression": repeated_cv_control(texts, labels, True),
        "tfidf_logistic_regression": repeated_cv_control(texts, labels, False),
    }
    result = {
        "dataset": "indian_set",
        "status": "OK",
        "rows": int(len(frame)),
        "decision_threshold": 0.5,
        "bootstrap": {"resamples": 1000, "seed": SEED, "confidence_level": 0.95},
        "model_metrics": metrics,
        "breakdowns": breakdowns,
        "set_quirk_controls": controls,
        "text_redistribution": "No row text is stored in this result.",
    }
    result_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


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
        if result.get("dataset") == "indian_set" and result.get("status") == "OK":
            lines.extend(
                [
                    "## Indian claims set",
                    "",
                    "This is evidence from a small local pilot set, not a general accuracy estimate. The production artifacts are fixed; no retraining occurs. All point metrics use a 0.5 real-probability threshold. Confidence intervals are percentile bootstrap intervals from 1,000 resamples with seed 42.",
                    "",
                    "| Model | Balanced accuracy | 95% CI | ROC-AUC | False-claim recall | Real recall |",
                    "|---|---:|---:|---:|---:|---:|",
                ]
            )
            for key, metrics in result["model_metrics"].items():
                ci = metrics["bootstrap"]["balanced_accuracy_ci"]
                lines.append(
                    f"| {key} | {metrics['balanced_accuracy']:.4f} | [{ci[0]:.4f}, {ci[1]:.4f}] | {metrics['roc_auc']:.4f} | {metrics['per_class_recall']['false_claim']:.4f} | {metrics['per_class_recall']['real']:.4f} |"
                )
            lines.extend(
                [
                    "",
                    "Breakdowns and confusion-matrix confidence intervals are stored in `results/indian_set.json`; no source row text is stored.",
                    "",
                    "| Breakdown | Rows | Ensemble balanced accuracy | Ensemble 95% CI | False-claim recall | Real recall |",
                    "|---|---:|---:|---:|---:|---:|",
                ]
            )
            for name, breakdown in result["breakdowns"].items():
                ensemble = breakdown["metrics"]["ensemble"]
                if ensemble.get("status") == "NOT FOUND":
                    lines.append(f"| {name} | {breakdown['rows']} | NOT FOUND | — | — | — |")
                else:
                    ci = ensemble["bootstrap"]["balanced_accuracy_ci"]
                    lines.append(
                        f"| {name} | {breakdown['rows']} | {ensemble['balanced_accuracy']:.4f} | [{ci[0]:.4f}, {ci[1]:.4f}] | {ensemble['per_class_recall']['false_claim']:.4f} | {ensemble['per_class_recall']['real']:.4f} |"
                    )
            lines.extend(
                [
                    "",
                    "Set-quirk controls (not production-model results):",
                    "",
                    f"- Length-only logistic regression: `{json.dumps(result['set_quirk_controls']['length_only_logistic_regression'], sort_keys=True)}`",
                    f"- TF-IDF + logistic regression: `{json.dumps(result['set_quirk_controls']['tfidf_logistic_regression'], sort_keys=True)}`",
                    "",
                    "Reproduce: `python experiments/phase_c/eval_harness.py --evaluate --dataset indian_set --force`",
                    "",
                ]
            )
            continue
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
                if name == "indian_set":
                    evaluate_indian_set(
                        args.data_root,
                        args.models_dir,
                        args.calibration_report,
                        args.output,
                        args.force,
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
