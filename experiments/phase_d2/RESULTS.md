# Fact-check benchmark (D2)

This benchmark calls the production `factcheck.search_factchecks` path once per local Indian claims-set row, clears the matcher cache between rows, and waits 0.3 seconds between rows. The local per-row file is gitignored and contains only row IDs and aggregate fields; it never contains claim text or API responses.

The false-claim rows were themselves collected from the same Google Fact Check API, so coverage is circular and optimistic. The real subset is small (`n=25`), and results depend on the Google index at run time. These are matcher coverage and false-match rates on a small pilot set, not accuracy.

## Run

```powershell
$env:FACTCHECK_API_KEY = "<your key>"
.venv\Scripts\python.exe experiments\phase_d2\factcheck_benchmark.py
```

Aggregates are stored in `results/factcheck_benchmark.json`. No aggregate is invented when the key or local data is unavailable; the JSON records the resulting status/reason.

## Current local run

Status: `NOT RUN` — `FACTCHECK_API_KEY` was not present in the execution environment. The 63 local rows were processed through the no-key path, but no coverage, false-match, abstain-rate, transport-failure, or latency aggregates were computed.
