"""Generate the model evidence table and model card from committed JSON evidence."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCES = {
    "indian": ROOT / "experiments/phase_c/results/indian_set.json",
    "factcheck": ROOT / "experiments/phase_d2/results/factcheck_benchmark.json",
    "shortcut": ROOT / "experiments/phase_e2/results/shortcut_test.json",
    "model_metadata": ROOT / "evaluation_results/phase2_calibration_report.json",
    "grouped": ROOT / "evaluation_results/group_aware_model_evaluation/v3/outer_test_metrics.json",
}


def load_sources(sources: dict[str, Path]) -> dict[str, Any]:
    return {name: json.loads(path.read_text(encoding="utf-8")) for name, path in sources.items()}


def pct(value: float | None) -> str:
    return "NOT FOUND" if value is None else f"{value * 100:.2f}%"


def ci(values: list[float] | None) -> str:
    return "NOT FOUND" if values is None else f"[{pct(values[0])}, {pct(values[1])}]"


def source_label(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def evidence_rows(data: dict[str, Any], sources: dict[str, Path]) -> list[tuple[str, str, str]]:
    rows: list[tuple[str, str, str]] = []
    grouped = data["grouped"]["all_keys_v1"]["calibrated"]
    rows.extend(
        [
            ("Primary grouped in-domain — held-out accuracy", pct(grouped["accuracy"]), source_label(sources["grouped"])),
            ("Primary grouped in-domain — Brier score", f"{grouped['brier_score']:.6f}", source_label(sources["grouped"])),
            ("Primary grouped in-domain — ECE", f"{grouped['ece_uniform_10_bins']:.6f}", source_label(sources["grouped"])),
            ("Primary grouped in-domain — held-out row count", str(grouped["n"]), source_label(sources["grouped"])),
        ]
    )
    metadata = data["model_metadata"]
    for key, model in metadata["models"].items():
        rows.append((f"Production pipeline — grouped held-out accuracy — {model['name']}", pct(model["held_out"]["accuracy"]), source_label(sources["model_metadata"])))
    rows.append(("Production five-model ensemble — duplicate-aware grouped held-out accuracy", pct(metadata["ensemble"]["held_out"]["accuracy"]), source_label(sources["model_metadata"])))

    indian = data["indian"]["model_metrics"]["ensemble"]
    rows.extend(
        [
            ("Indian pilot — ensemble row count", str(indian["rows"]), source_label(sources["indian"])),
            ("Indian pilot — ensemble balanced accuracy", pct(indian["balanced_accuracy"]), source_label(sources["indian"])),
            ("Indian pilot — ensemble ROC-AUC", pct(indian["roc_auc"]), source_label(sources["indian"])),
            ("Indian pilot — ensemble false-claim recall", pct(indian["per_class_recall"]["false_claim"]), source_label(sources["indian"])),
            ("Indian pilot — ensemble real recall", pct(indian["per_class_recall"]["real"]), source_label(sources["indian"])),
            ("Indian pilot — ensemble balanced-accuracy bootstrap CI", ci(indian["bootstrap"]["balanced_accuracy_ci"]), source_label(sources["indian"])),
        ]
    )

    factcheck = data["factcheck"]
    subgroup = factcheck["subgroup_rates"]
    for group in ("false_claim", "real_news", "real_rated_true"):
        card = subgroup[group]["card_rate"]
        rows.append((f"Fact-check benchmark — {group} card rate", f"{pct(card['rate'])} ({card['successes']}/{card['eligible']})", source_label(sources["factcheck"])))
        rows.append((f"Fact-check benchmark — {group} card-rate CI", ci(card["wilson_95_ci"]), source_label(sources["factcheck"])))

    shortcut = data["shortcut"]["groups"]
    for group in ("false_claim", "real_news", "real_rated_true"):
        comparison = shortcut[group]["prefix"]["reuters_vs_original"]["ensemble"]
        neutral = shortcut[group]["prefix"]["neutral_vs_original"]["ensemble"]
        rows.append((f"Shortcut test — {group} Reuters-prefix ensemble mean change", f"{comparison['probability']['mean_change']:.6f}", source_label(sources["shortcut"])))
        rows.append((f"Shortcut test — {group} neutral-prefix ensemble mean change", f"{neutral['probability']['mean_change']:.6f}", source_label(sources["shortcut"])))
        rows.append((f"Shortcut test — {group} Reuters-prefix ensemble label-flip share", pct(comparison["predicted_label_flip"]["share"]), source_label(sources["shortcut"])))

    return rows


def write_evidence_table(path: Path, data: dict[str, Any], sources: dict[str, Path]) -> None:
    lines = [
        "# Evidence table",
        "",
        "Every value below is generated from a committed source file; the source path is shown for each row.",
        "",
        "| Evidence | Value | Source file |",
        "|---|---:|---|",
    ]
    lines.extend(f"| {name} | {value} | `{source}` |" for name, value, source in evidence_rows(data, sources))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_model_card(path: Path, data: dict[str, Any], sources: dict[str, Path]) -> None:
    grouped = data["grouped"]["all_keys_v1"]["calibrated"]
    metadata = data["model_metadata"]
    indian = data["indian"]["model_metrics"]["ensemble"]
    factcheck = data["factcheck"]["subgroup_rates"]
    shortcut = data["shortcut"]["groups"]
    lines = [
        "# TruthScan model card",
        "",
        "This card describes the committed production artifacts and the committed evaluation evidence. It is generated from the result files listed in the evidence table.",
        "",
        "## Intended use",
        "",
        "TruthScan is a research and engineering demonstration that scores whether submitted English news text resembles the writing patterns learned from an ISOT-style fake/real news dataset. It can be used for model auditing, API demonstrations, and investigating style-based classification behavior.",
        "",
        "## Out-of-scope uses",
        "",
        "Do not use the style score as a fact-check, truth judgment, moderation decision, legal or journalistic determination, or evidence about a person or publisher. Do not treat confidence as factual certainty. The fact-check layer only finds existing published reviews.",
        "",
        "## Training data and task",
        "",
        "The production ensemble was trained on ISOT-style real and fake news articles: a labeled corpus for classifying article text, not a live fact-check database. The data contain source, topic, time, and formatting mixtures, so the model can learn writing style and publisher artifacts as well as topical language. The production artifacts are fixed for this card; this branch does not retrain them.",
        "",
        "## Metrics",
        "",
        "### Primary grouped in-domain evaluation",
        "",
        f"{pct(grouped['accuracy'])} is the stricter nested v3 result: selected Decision Tree, sigmoid calibration, and TF-IDF/SVD fit on the 64% proper-fit partition, evaluated on the outer {grouped['n']:,}-row duplicate-aware held-out set. It is an in-domain (ISOT-style) result, not a measure of real-world accuracy.",
        "The stored grouped ROC-AUC is omitted because it equals balanced accuracy to every digit, which indicates it was computed from hard predictions rather than probabilities.",
        "",
        "| Metric | Value | Source |",
        "|---|---:|---|",
        f"| Accuracy | {pct(grouped['accuracy'])} | `{source_label(sources['grouped'])}` |",
        f"| Brier score | {grouped['brier_score']:.6f} | `{source_label(sources['grouped'])}` |",
        f"| ECE | {grouped['ece_uniform_10_bins']:.6f} | `{source_label(sources['grouped'])}` |",
        f"| Held-out rows | {grouped['n']} | `{source_label(sources['grouped'])}` |",
        "",
        "### Production pipeline (grouped held-out set)",
        "",
        f"The production five-model ensemble reaches {pct(metadata['ensemble']['held_out']['accuracy'])} on the same {grouped['n']:,}-row duplicate-aware grouped held-out set using the train_production.py pipeline (isotonic calibration; GBC with 200 trees). This and the nested v3 result above are different pipelines; both are in-domain (ISOT-style), and neither measures real-world accuracy.",
        "",
        "| Model | Accuracy | Source |",
        "|---|---:|---|",
    ]
    for key, model in metadata["models"].items():
        lines.append(f"| {model['name']} | {pct(model['held_out']['accuracy'])} | `{source_label(sources['model_metadata'])}` |")
    lines.append(f"| Five-model ensemble | {pct(metadata['ensemble']['held_out']['accuracy'])} | `{source_label(sources['model_metadata'])}` |")
    lines.extend(
        [
            "",
            "### External Indian pilot set",
            "",
            "This is a small pilot set, not a general accuracy estimate. The ensemble metrics below show that the style score is close to chance outside the ISOT-style distribution.",
            "",
            "| Metric | Value | Source |",
            "|---|---:|---|",
            f"| Rows | {indian['rows']} | `{source_label(sources['indian'])}` |",
            f"| Balanced accuracy | {pct(indian['balanced_accuracy'])} | `{source_label(sources['indian'])}` |",
            f"| ROC-AUC | {pct(indian['roc_auc'])} | `{source_label(sources['indian'])}` |",
            f"| False-claim recall | {pct(indian['per_class_recall']['false_claim'])} | `{source_label(sources['indian'])}` |",
            f"| Real recall | {pct(indian['per_class_recall']['real'])} | `{source_label(sources['indian'])}` |",
            "",
            "The Indian set is claim-style and topic-skewed, so it is evidence of weakness on this pilot—not a population estimate.",
            "",
            "## Known failure modes",
            "",
            "### Shortcut learning",
            "",
            "The Phase E1 feature audit identifies source and web-format features such as `reuters`, `washington reuters`, image-credit terms, and embedded-tweet or watch/read prompts among influential coefficients. The Phase E2 perturbation test provides direct sensitivity evidence:",
            "",
            "| Group | n | Reuters prefix ensemble mean change | Neutral prefix ensemble mean change | Reuters label-flip share | Source |",
            "|---|---:|---:|---:|---:|---|",
        ]
    )
    for group in ("false_claim", "real_news", "real_rated_true"):
        result = shortcut[group]
        reuters = result["prefix"]["reuters_vs_original"]["ensemble"]
        neutral = result["prefix"]["neutral_vs_original"]["ensemble"]
        lines.append(
            f"| {group} | {result['n']} | {reuters['probability']['mean_change']:.6f} | {neutral['probability']['mean_change']:.6f} | "
            f"{pct(reuters['predicted_label_flip']['share'])} | `{source_label(sources['shortcut'])}` |"
        )
    lines.extend(
        [
            "",
            "The Reuters-prefix movement is the source-style effect; the neutral prefix is a perturbation control. This is a model-weakness result, not a fact-check.",
            "",
            "### Short text and ensemble disagreement",
            "",
            "The API abstains from displaying a style verdict for short inputs while retaining raw per-model scores for transparency. The threshold is a conservative engineering rule, not a tuned performance claim. On the Indian pilot, the ensemble's real recall is zero while its false-claim recall is high, showing a severe class-direction failure on this small set. Individual models can disagree with the ensemble and with one another, especially on real articles; that disagreement is not evidence that any article is true or false.",
            "",
            "## Fact-check layer",
            "",
            "When the user enables the checkbox, extracted claim sentences are sent to Google's Fact Check Tools API. The layer searches for existing fact-checks; it does not verify a new claim or invent a verdict. The UI states this limitation.",
            "",
            "| Group | Card rate | Source |",
            "|---|---:|---|",
        ]
    )
    for group in ("false_claim", "real_news", "real_rated_true"):
        card = factcheck[group]["card_rate"]
        lines.append(f"| {group} | {pct(card['rate'])} ({card['successes']}/{card['eligible']}) | `{source_label(sources['factcheck'])}` |")
    lines.extend(
        [
            "",
            "Important caveats: false-claim rows were collected from the same Google API, so coverage is circular and optimistic. The real-news false-match estimate has only the small real-news subgroup shown in the evidence table. Results depend on the Google index and network behavior at run time. Rated-true rows are correct-hit candidates, not false matches.",
            "",
            "## Privacy, storage, and logging",
            "",
            "Claim sentences are sent to Google only when fact-check lookup is enabled. The API key is read from the `FACTCHECK_API_KEY` environment variable. The code logs hashed query ids, hit counts, timings, and the titles of Google results it rejected; it does not log submitted text or the API key. The frontend history stores only mode, label, confidence, and timestamp. Review deployment logging settings before using sensitive text.",
            "",
            "## Ethical considerations and limitations",
            "",
            "This system can reproduce source, topic, time, language, and formatting biases in its training distribution. It may over-flag unfamiliar outlets or claim-like prose and underperform on other countries, languages, genres, and current events. A high score can reflect style similarity rather than falsehood. Human review, source diversity, and independent evidence are required for consequential use.",
            "",
            "## Maintenance and monitoring plan",
            "",
            "Keep the artifact manifest and calibration report versioned with the deployed bundle. Re-run grouped and cross-source evaluations when data, preprocessing, or artifacts change. Monitor abstention rates, per-class recall, external balanced accuracy, shortcut perturbation sensitivity, fact-check transport failures, and latency. Treat any change in source mix or API behavior as a reason to regenerate this card and review the limitations.",
            "",
            "## Reproduction",
            "",
            "The commands below use committed scripts and local artifacts. They do not include or print an API key.",
            "",
            "```powershell",
            ".venv\\Scripts\\python.exe docs\\generate_evidence_table.py",
            ".venv\\Scripts\\python.exe experiments\\phase_c\\eval_harness.py --evaluate --dataset indian_set --force",
            ".venv\\Scripts\\python.exe experiments\\phase_e2\\shortcut_test.py",
            ".venv\\Scripts\\python.exe experiments\\phase_d2\\factcheck_benchmark.py",
            ".venv\\Scripts\\python.exe experiments\\phase_e1\\global_features.py",
            "```",
            "",
            "The fact-check benchmark requires the ignored local Indian CSV and a configured fact-check key to rerun live; without them it reports that the run was not available rather than fabricating metrics. The global feature audit requires the committed production artifacts. See the generated [evidence table](EVIDENCE_TABLE.md) for the source file behind every reported value.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence-output", type=Path, default=ROOT / "docs/EVIDENCE_TABLE.md")
    parser.add_argument("--model-card-output", type=Path, default=ROOT / "docs/MODEL_CARD.md")
    args = parser.parse_args()
    sources = DEFAULT_SOURCES
    data = load_sources(sources)
    write_evidence_table(args.evidence_output, data, sources)
    write_model_card(args.model_card_output, data, sources)
    print(f"Wrote {args.evidence_output} and {args.model_card_output}")


if __name__ == "__main__":
    main()
