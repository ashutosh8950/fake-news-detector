# Indian hand-built evaluation set

Copy the completed CSV to `indian_set.csv`; it is intentionally gitignored. The
required columns are exactly those in `TEMPLATE.csv`. Use `real` for a factual
article and `false_claim` for a factually false claim.

Real articles should come from mainstream outlets. False claims should come
from fact-checkers. To reduce the publisher shortcut, also include a smaller
group of factual reports from the fact-checkers' own sites (their true
verdicts). The harness reports results separately by `source_name` and by the
optional group marker in `notes`.

For explicit group reporting, put one of these markers in `notes`:
`[group:mainstream_real]`, `[group:fact_checker_false_claim]`, or
`[group:fact_checker_true_report]`. Rows without a marker are reported as
`unmarked`.

Run validation with:

```powershell
python experiments/phase_c/indian_set/validate_set.py experiments/phase_c/indian_set/indian_set.csv
```

The validator rejects zero-row data files. Use `--allow-empty` only when
checking `TEMPLATE.csv`.
