# Fact-check benchmark (D2)

This benchmark calls the production `factcheck.search_factchecks` path once per local Indian claims-set row, clears the matcher cache between rows, and waits 0.3 seconds between rows. The local per-row file is gitignored and contains only row IDs and aggregate fields; it never contains claim text or API responses.

The false-claim rows were themselves collected from the same Google Fact Check API, so coverage is circular and optimistic. The real subset is small (`n=25`), and results depend on the Google index at run time. These are matcher coverage and false-match rates on a small pilot set, not accuracy.

## Run

```powershell
$env:FACTCHECK_API_KEY = "<your key>"
.venv\Scripts\python.exe experiments\phase_d2\factcheck_benchmark.py
```

Aggregates are stored in `results/factcheck_benchmark.json`. No aggregate is invented when the key or local data is unavailable; the JSON records the resulting status/reason.

## D3 subgroup breakdown

The local CSV has columns `id`, `text`, `label`, `source_name`, `url`, `date`, `language`, and `notes`. I use `notes == "rated true"` for `real_rated_true` (14 rows), and `notes` beginning with `news excerpt` for `real_news` (11 rows). The remaining 38 rows are `false_claim`.

The following aggregates come from the existing local per-row run; no claim text or Google response is committed. Wilson intervals are 95% intervals. Transport failures are excluded from each rate (there were none in this run).

| subgroup | card rate | top strong | top weak |
|---|---:|---:|---:|
| false_claim (n=38; cards 30/38) | 78.95% [63.65%, 88.93%] | 80.00% [62.69%, 90.49%] (24/30 cards) | 20.00% [9.51%, 37.31%] (6/30 cards) |
| real_news (n=11; cards 1/11) | 9.09% [1.62%, 37.74%] | 0.00% [0.00%, 79.35%] (0/1 card) | 100.00% [20.65%, 100.00%] (1/1 card) |
| real_rated_true (n=14; cards 8/14) | 57.14% [32.59%, 78.62%] | 100.00% [67.56%, 100.00%] (8/8 cards) | 0.00% [0.00%, 32.44%] (0/8 cards) |

Cards shown for `real_rated_true` rows are correct hits, not false matches. `real_news` is the only true false-match estimate in this set, and it has only n=11, so its confidence interval is necessarily very wide.

The benchmark's overall false-claim coverage was 78.95% [63.65%, 88.93%] (30/38), and the overall real-row card rate was 36.00% [20.25%, 55.48%] (9/25). These are matcher coverage and false-match rates, not accuracy; the false-claim coverage is circular because those rows came from the same API.

The per-row file is local-only and ignored by Git. To rerun with a live key, use:

```powershell
$env:FACTCHECK_API_KEY = "<your key>"
.venv\Scripts\python.exe experiments\phase_d2\factcheck_benchmark.py --input experiments\phase_c\indian_set\indian_set.csv --local-output experiments\phase_d2\local_rows.csv --results experiments\phase_d2\results\factcheck_benchmark.json
```
