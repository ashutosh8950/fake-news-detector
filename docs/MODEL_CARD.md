# TruthScan model card

This card describes the committed production artifacts and the committed evaluation evidence. It is generated from the result files listed in the evidence table.

## Intended use

TruthScan is a research and engineering demonstration that scores whether submitted English news text resembles the writing patterns learned from an ISOT-style fake/real news dataset. It can be used for model auditing, API demonstrations, and investigating style-based classification behavior.

## Out-of-scope uses

Do not use the style score as a fact-check, truth judgment, moderation decision, legal or journalistic determination, or evidence about a person or publisher. Do not treat confidence as factual certainty. The fact-check layer only finds existing published reviews.

## Training data and task

The production ensemble was trained on ISOT-style real and fake news articles: a labeled corpus for classifying article text, not a live fact-check database. The data contain source, topic, time, and formatting mixtures, so the model can learn writing style and publisher artifacts as well as topical language. The production artifacts are fixed for this card; this branch does not retrain them.

## Metrics

### Primary grouped in-domain evaluation

96.39% is the stricter nested v3 result: selected Decision Tree, sigmoid calibration, and TF-IDF/SVD fit on the 64% proper-fit partition, evaluated on the outer 3,653-row duplicate-aware held-out set. It is an in-domain (ISOT-style) result, not a measure of real-world accuracy.
The stored grouped ROC-AUC is omitted because it equals balanced accuracy to every digit, which indicates it was computed from hard predictions rather than probabilities.

| Metric | Value | Source |
|---|---:|---|
| Accuracy | 96.39% | `evaluation_results/group_aware_model_evaluation/v3/outer_test_metrics.json` |
| Brier score | 0.034900 | `evaluation_results/group_aware_model_evaluation/v3/outer_test_metrics.json` |
| ECE | 0.013305 | `evaluation_results/group_aware_model_evaluation/v3/outer_test_metrics.json` |
| Held-out rows | 3653 | `evaluation_results/group_aware_model_evaluation/v3/outer_test_metrics.json` |

### Production pipeline (grouped held-out set)

The production five-model ensemble reaches 98.44% on the same 3,653-row duplicate-aware grouped held-out set using the train_production.py pipeline (isotonic calibration; GBC with 200 trees). This and the nested v3 result above are different pipelines; both are in-domain (ISOT-style), and neither measures real-world accuracy.

| Model | Accuracy | Source |
|---|---:|---|
| Logistic Regression | 97.43% | `evaluation_results/phase2_calibration_report.json` |
| Decision Tree | 98.66% | `evaluation_results/phase2_calibration_report.json` |
| Gradient Boosting | 98.66% | `evaluation_results/phase2_calibration_report.json` |
| Naive Bayes | 94.96% | `evaluation_results/phase2_calibration_report.json` |
| Linear SVC | 97.84% | `evaluation_results/phase2_calibration_report.json` |
| Five-model ensemble | 98.44% | `evaluation_results/phase2_calibration_report.json` |

### External Indian pilot set

This is a small pilot set, not a general accuracy estimate. The ensemble metrics below show that the style score is close to chance outside the ISOT-style distribution.

| Metric | Value | Source |
|---|---:|---|
| Rows | 63 | `experiments/phase_c/results/indian_set.json` |
| Balanced accuracy | 48.68% | `experiments/phase_c/results/indian_set.json` |
| ROC-AUC | 55.05% | `experiments/phase_c/results/indian_set.json` |
| False-claim recall | 97.37% | `experiments/phase_c/results/indian_set.json` |
| Real recall | 0.00% | `experiments/phase_c/results/indian_set.json` |

The Indian set is claim-style and topic-skewed, so it is evidence of weakness on this pilot—not a population estimate.

## Known failure modes

### Shortcut learning

The Phase E1 feature audit identifies source and web-format features such as `reuters`, `washington reuters`, image-credit terms, and embedded-tweet or watch/read prompts among influential coefficients. The Phase E2 perturbation test provides direct sensitivity evidence:

| Group | n | Reuters prefix ensemble mean change | Neutral prefix ensemble mean change | Reuters label-flip share | Source |
|---|---:|---:|---:|---:|---|
| false_claim | 38 | 0.713487 | 0.002535 | 94.74% | `experiments/phase_e2/results/shortcut_test.json` |
| real_news | 11 | 0.722669 | 0.006897 | 100.00% | `experiments/phase_e2/results/shortcut_test.json` |
| real_rated_true | 14 | 0.686842 | 0.003375 | 100.00% | `experiments/phase_e2/results/shortcut_test.json` |

The Reuters-prefix movement is the source-style effect; the neutral prefix is a perturbation control. This is a model-weakness result, not a fact-check.

### Short text and ensemble disagreement

The API abstains from displaying a style verdict for short inputs while retaining raw per-model scores for transparency. The threshold is a conservative engineering rule, not a tuned performance claim. On the Indian pilot, the ensemble's real recall is zero while its false-claim recall is high, showing a severe class-direction failure on this small set. Individual models can disagree with the ensemble and with one another, especially on real articles; that disagreement is not evidence that any article is true or false.

## Fact-check layer

When the user enables the checkbox, extracted claim sentences are sent to Google's Fact Check Tools API. The layer searches for existing fact-checks; it does not verify a new claim or invent a verdict. The UI states this limitation.

| Group | Card rate | Source |
|---|---:|---|
| false_claim | 78.95% (30/38) | `experiments/phase_d2/results/factcheck_benchmark.json` |
| real_news | 9.09% (1/11) | `experiments/phase_d2/results/factcheck_benchmark.json` |
| real_rated_true | 57.14% (8/14) | `experiments/phase_d2/results/factcheck_benchmark.json` |

Important caveats: false-claim rows were collected from the same Google API, so coverage is circular and optimistic. The real-news false-match estimate has only the small real-news subgroup shown in the evidence table. Results depend on the Google index and network behavior at run time. Rated-true rows are correct-hit candidates, not false matches.

## Privacy, storage, and logging

Claim sentences are sent to Google only when fact-check lookup is enabled. The API key is read from the `FACTCHECK_API_KEY` environment variable. The code logs hashed query ids, hit counts, timings, and the titles of Google results it rejected; it does not log submitted text or the API key. The frontend history stores only mode, label, confidence, and timestamp. Review deployment logging settings before using sensitive text.

## Ethical considerations and limitations

This system can reproduce source, topic, time, language, and formatting biases in its training distribution. It may over-flag unfamiliar outlets or claim-like prose and underperform on other countries, languages, genres, and current events. A high score can reflect style similarity rather than falsehood. Human review, source diversity, and independent evidence are required for consequential use.

## Maintenance and monitoring plan

Keep the artifact manifest and calibration report versioned with the deployed bundle. Re-run grouped and cross-source evaluations when data, preprocessing, or artifacts change. Monitor abstention rates, per-class recall, external balanced accuracy, shortcut perturbation sensitivity, fact-check transport failures, and latency. Treat any change in source mix or API behavior as a reason to regenerate this card and review the limitations.

## Reproduction

The commands below use committed scripts and local artifacts. They do not include or print an API key.

```powershell
.venv\Scripts\python.exe docs\generate_evidence_table.py
.venv\Scripts\python.exe experiments\phase_c\eval_harness.py --evaluate --dataset indian_set --force
.venv\Scripts\python.exe experiments\phase_e2\shortcut_test.py
.venv\Scripts\python.exe experiments\phase_d2\factcheck_benchmark.py
.venv\Scripts\python.exe experiments\phase_e1\global_features.py
```

The fact-check benchmark requires the ignored local Indian CSV and a configured fact-check key to rerun live; without them it reports that the run was not available rather than fabricating metrics. The global feature audit requires the committed production artifacts. See the generated [evidence table](EVIDENCE_TABLE.md) for the source file behind every reported value.
