# Indian claims set

- Provenance: claims obtained through the Google Fact Check Tools API from the named fact-checking publishers in the local CSV; news sentences came from the named news outlets in the local CSV.
- License: UNVERIFIED. Third-party source text is not redistributed by this repository.
- Label type: per-item claim/news-sentence label (`false_claim` or `real`).
- Language: English, according to the local-set construction rules.
- Local row count: 63 when this evaluation was run.
- Label counts: `false_claim=38`, `real=25`.
- Rated-true subset: 14 rows. Real-news rows whose notes field is empty: 0 rows in this local file; 11 other real rows carry news-excerpt notes.
- Source counts: Alt News=12, BOOM=12, FACTLY=12, The Quint=12, NDTV=7, vishvasnews.com=4, Indian Express=2, Hindustan Times=1, Business Standard=1.
- Known limits: small n; topic skew toward army/China/Pakistan; claim-style versus news-style text; 7 of 11 news rows are from NDTV in the intended news subset description.
- Interpretation: results are evidence on a small pilot set, not a general accuracy estimate.
- Reproducibility: `python experiments/phase_c/eval_harness.py --evaluate --dataset indian_set --force` (requires the ignored local CSV and local production artifacts).

The third-party text remains local and is not copied into committed reports, tests, or result files.
