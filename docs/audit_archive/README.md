# Duplicate-aware split archive

This directory retains the duplicate-aware split manifests that the current
code still reads.

## `duplicate_aware/final_v5/`

The only retained revision. Both `train_production.py` and
`experiments/phase_b/common.py` read its `primary/split_manifest.csv` as the
canonical duplicate-aware split, together with the companion
`body_combined_only` and `low_information_title_v1` variants.

Earlier superseded revisions (`primary`, `final`, `final_v2`–`final_v4`), the
dated release and audit folders, and the loose audit reports were removed in
this cleanup pass. They are preserved in the git tag
`archive-before-cleanup`.
