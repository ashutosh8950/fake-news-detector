# Evidence table

Every value below is generated from a committed source file; the source path is shown for each row.

| Evidence | Value | Source file |
|---|---:|---|
| Primary grouped in-domain — held-out accuracy | 96.39% | `evaluation_results/group_aware_model_evaluation/v3/outer_test_metrics.json` |
| Primary grouped in-domain — Brier score | 0.034900 | `evaluation_results/group_aware_model_evaluation/v3/outer_test_metrics.json` |
| Primary grouped in-domain — ECE | 0.013305 | `evaluation_results/group_aware_model_evaluation/v3/outer_test_metrics.json` |
| Primary grouped in-domain — held-out row count | 3653 | `evaluation_results/group_aware_model_evaluation/v3/outer_test_metrics.json` |
| Production pipeline — grouped held-out accuracy — Logistic Regression | 97.43% | `evaluation_results/phase2_calibration_report.json` |
| Production pipeline — grouped held-out accuracy — Decision Tree | 98.66% | `evaluation_results/phase2_calibration_report.json` |
| Production pipeline — grouped held-out accuracy — Gradient Boosting | 98.66% | `evaluation_results/phase2_calibration_report.json` |
| Production pipeline — grouped held-out accuracy — Naive Bayes | 94.96% | `evaluation_results/phase2_calibration_report.json` |
| Production pipeline — grouped held-out accuracy — Linear SVC | 97.84% | `evaluation_results/phase2_calibration_report.json` |
| Production five-model ensemble — duplicate-aware grouped held-out accuracy | 98.44% | `evaluation_results/phase2_calibration_report.json` |
| Indian pilot — ensemble row count | 63 | `experiments/phase_c/results/indian_set.json` |
| Indian pilot — ensemble balanced accuracy | 48.68% | `experiments/phase_c/results/indian_set.json` |
| Indian pilot — ensemble ROC-AUC | 55.05% | `experiments/phase_c/results/indian_set.json` |
| Indian pilot — ensemble false-claim recall | 97.37% | `experiments/phase_c/results/indian_set.json` |
| Indian pilot — ensemble real recall | 0.00% | `experiments/phase_c/results/indian_set.json` |
| Indian pilot — ensemble balanced-accuracy bootstrap CI | [45.95%, 50.00%] | `experiments/phase_c/results/indian_set.json` |
| Fact-check benchmark — false_claim card rate | 78.95% (30/38) | `experiments/phase_d2/results/factcheck_benchmark.json` |
| Fact-check benchmark — false_claim card-rate CI | [63.65%, 88.93%] | `experiments/phase_d2/results/factcheck_benchmark.json` |
| Fact-check benchmark — real_news card rate | 9.09% (1/11) | `experiments/phase_d2/results/factcheck_benchmark.json` |
| Fact-check benchmark — real_news card-rate CI | [1.62%, 37.74%] | `experiments/phase_d2/results/factcheck_benchmark.json` |
| Fact-check benchmark — real_rated_true card rate | 57.14% (8/14) | `experiments/phase_d2/results/factcheck_benchmark.json` |
| Fact-check benchmark — real_rated_true card-rate CI | [32.59%, 78.62%] | `experiments/phase_d2/results/factcheck_benchmark.json` |
| Shortcut test — false_claim Reuters-prefix ensemble mean change | 0.713487 | `experiments/phase_e2/results/shortcut_test.json` |
| Shortcut test — false_claim neutral-prefix ensemble mean change | 0.002535 | `experiments/phase_e2/results/shortcut_test.json` |
| Shortcut test — false_claim Reuters-prefix ensemble label-flip share | 94.74% | `experiments/phase_e2/results/shortcut_test.json` |
| Shortcut test — real_news Reuters-prefix ensemble mean change | 0.722669 | `experiments/phase_e2/results/shortcut_test.json` |
| Shortcut test — real_news neutral-prefix ensemble mean change | 0.006897 | `experiments/phase_e2/results/shortcut_test.json` |
| Shortcut test — real_news Reuters-prefix ensemble label-flip share | 100.00% | `experiments/phase_e2/results/shortcut_test.json` |
| Shortcut test — real_rated_true Reuters-prefix ensemble mean change | 0.686842 | `experiments/phase_e2/results/shortcut_test.json` |
| Shortcut test — real_rated_true neutral-prefix ensemble mean change | 0.003375 | `experiments/phase_e2/results/shortcut_test.json` |
| Shortcut test — real_rated_true Reuters-prefix ensemble label-flip share | 100.00% | `experiments/phase_e2/results/shortcut_test.json` |
