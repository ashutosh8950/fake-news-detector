# Phase C1 Cross-Source Evaluation

The harness uses the current calibrated production ensemble without retraining. It reuses the Phase B exact-normalization and 5-word MinHash/Jaccard overlap filter, then scores source groups independently. A missing `source` column is treated as one group and is flagged in the dataset datasheet.

Reproduction command:

```powershell
python experiments/phase_c/eval_harness.py --prepare --evaluate --external-root experiments/phase_b/external
```

The local run used the existing model bundle and external files outside Git. It was stopped by the 600-second wall-clock limit before writing metrics; therefore no metric is estimated or invented here. The command above is the single reproducible evaluation command.

| Dataset/source | Accuracy | Balanced accuracy | ROC-AUC | Confidence < 0.6 | Status |
|---|---:|---:|---:|---:|---|
| ISOT | NOT FOUND | NOT FOUND | NOT FOUND | NOT FOUND | Evaluation exceeded 600-second local limit |
| polsci_fake_news | NOT FOUND | NOT FOUND | NOT FOUND | NOT FOUND | Evaluation exceeded 600-second local limit |
| realfakenews | NOT FOUND | NOT FOUND | NOT FOUND | NOT FOUND | Evaluation exceeded 600-second local limit |
| fake_news_formated per dataset_id | NOT FOUND | NOT FOUND | NOT FOUND | NOT FOUND | Evaluation exceeded 600-second local limit |

The harness does not download datasets or models. Supply the ignored Phase B parquet files and the current calibrated model bundle locally before running the command.
