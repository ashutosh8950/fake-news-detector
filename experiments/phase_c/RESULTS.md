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

## indian_set

Status: `NOT FOUND`
Filter stats: `{}`
Reason: `Local indian_set.csv is absent; no download is attempted.`
Pre-cap counts: `{}`

| Source | Rows | Accuracy | Balanced accuracy | ROC-AUC | Confidence < 0.6 |
|---|---:|---:|---:|---:|---:|

Reproduce: `python experiments/phase_c/eval_harness.py --evaluate --dataset indian_set --external-root experiments/phase_b/external`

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

