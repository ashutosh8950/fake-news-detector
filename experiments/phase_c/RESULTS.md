# Phase C1 Cross-Source Evaluation

The production ensemble is fixed; no retraining occurs. Exact and Phase B 5-word MinHash/Jaccard near duplicates of ISOT are removed before scoring.

Each dataset is capped at 3,000 rows per (source, label) group, sampled with seed 42. The light-vs-spaCy check uses a fixed 2,000-row ISOT sample.

Light-vs-spaCy check: {"rows": 2000, "seed": 42, "spacy_accuracy": 0.989, "light_accuracy": 0.9845, "absolute_difference_points": 0.44999999999999485, "within_one_percentage_point": true}

## fake_news_formated

Status: `OK`
Filter stats: `{"exact_removed": 23129, "input": 46286, "near_removed": 44, "rows_after": 20836}`
Reason: ``
Pre-cap counts: `{"('fake_news_formated:1.0', 0)": 7840, "('fake_news_formated:1.0', 1)": 7364, "('fake_news_formated:6.0', 0)": 585, "('fake_news_formated:6.0', 1)": 1221, "('fake_news_formated:7.0', 0)": 1885, "('fake_news_formated:7.0', 1)": 1941}`

| Source | Rows | Accuracy | Balanced accuracy | ROC-AUC | Confidence < 0.6 |
|---|---:|---:|---:|---:|---:|
| fake_news_formated:1.0 | 6000 | 0.9947 | 0.9947 | 0.9998 | 0.0108 |
| fake_news_formated:6.0 | 1806 | 0.3876 | 0.5128 | 0.5319 | 0.1218 |
| fake_news_formated:7.0 | 3826 | 0.4660 | 0.4723 | 0.4939 | 0.0732 |

Reproduce: `python experiments/phase_c/eval_harness.py --evaluate --dataset fake_news_formated --external-root experiments/phase_b/external`

## Indian claims set

This is evidence from a small local pilot set, not a general accuracy estimate. The production artifacts are fixed; no retraining occurs. All point metrics use a 0.5 real-probability threshold. Confidence intervals are percentile bootstrap intervals from 1,000 resamples with seed 42.

| Model | Balanced accuracy | 95% CI | ROC-AUC | False-claim recall | Real recall |
|---|---:|---:|---:|---:|---:|
| lr | 0.4811 | [0.3976, 0.5682] | 0.5758 | 0.8421 | 0.1200 |
| dt | 0.5000 | [0.5000, 0.5000] | 0.5800 | 1.0000 | 0.0000 |
| gbc | 0.5000 | [0.5000, 0.5000] | 0.5589 | 1.0000 | 0.0000 |
| nb | 0.4984 | [0.3892, 0.6072] | 0.3584 | 0.2368 | 0.7600 |
| svc | 0.5205 | [0.4467, 0.6071] | 0.6489 | 0.9211 | 0.1200 |
| ensemble | 0.4868 | [0.4595, 0.5000] | 0.5505 | 0.9737 | 0.0000 |

Breakdowns and confusion-matrix confidence intervals are stored in `results/indian_set.json`; no source row text is stored.

| Breakdown | Rows | Ensemble balanced accuracy | Ensemble 95% CI | False-claim recall | Real recall |
|---|---:|---:|---:|---:|---:|
| false_claim | 38 | 0.9737 | [0.9211, 1.0000] | 0.9737 | 0.0000 |
| real_news_notes_empty | 0 | NOT FOUND | — | — | — |
| rated_true | 14 | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 |
| other_real_notes | 11 | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 |
| factchecker_clean_comparison | 52 | 0.4868 | [0.4571, 0.5000] | 0.9737 | 0.0000 |

Set-quirk controls (not production-model results):

- Length-only logistic regression: `{"balanced_accuracy": 0.499, "balanced_accuracy_ci": [0.4925, 0.5045000000000001], "folds": 25, "interpretation": "set-quirk control, not a production-model result", "n_repeats": 5, "seed": 42}`
- TF-IDF + logistic regression: `{"balanced_accuracy": 0.604, "balanced_accuracy_ci": [0.5680000000000001, 0.64], "folds": 25, "interpretation": "set-quirk control, not a production-model result", "n_repeats": 5, "seed": 42}`

Reproduce: `python experiments/phase_c/eval_harness.py --evaluate --dataset indian_set --force`

## ISOT

Status: `OK`
Filter stats: `{"exact_removed": 0, "input": 24353, "near_removed": 0, "rows_after": 24353}`
Reason: ``
Pre-cap counts: `{"('ISOT', 0)": 11107, "('ISOT', 1)": 13246}`

| Source | Rows | Accuracy | Balanced accuracy | ROC-AUC | Confidence < 0.6 |
|---|---:|---:|---:|---:|---:|
| ISOT | 6000 | 0.9903 | 0.9903 | 0.9995 | 0.0102 |

Reproduce: `python experiments/phase_c/eval_harness.py --evaluate --dataset ISOT --external-root experiments/phase_b/external`

## polsci_fake_news

Status: `OK`
Filter stats: `{"exact_removed": 0, "input": 480, "near_removed": 0, "rows_after": 480}`
Reason: ``
Pre-cap counts: `{"('polsci_fake_news', 0)": 240, "('polsci_fake_news', 1)": 240}`

| Source | Rows | Accuracy | Balanced accuracy | ROC-AUC | Confidence < 0.6 |
|---|---:|---:|---:|---:|---:|
| polsci_fake_news | 480 | 0.5229 | 0.5229 | 0.5845 | 0.1104 |

Reproduce: `python experiments/phase_c/eval_harness.py --evaluate --dataset polsci_fake_news --external-root experiments/phase_b/external`

## realfakenews

Status: `OK`
Filter stats: `{"exact_removed": 25734, "input": 108032, "near_removed": 31, "rows_after": 17159}`
Reason: ``
Pre-cap counts: `{"('realfakenews', 0)": 8839, "('realfakenews', 1)": 8320}`

| Source | Rows | Accuracy | Balanced accuracy | ROC-AUC | Confidence < 0.6 |
|---|---:|---:|---:|---:|---:|
| realfakenews | 6000 | 0.9870 | 0.9870 | 0.9978 | 0.0122 |

Reproduce: `python experiments/phase_c/eval_harness.py --evaluate --dataset realfakenews --external-root experiments/phase_b/external`

