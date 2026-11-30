"""Small synthetic tests for the Phase C fixed-model harness."""

from types import SimpleNamespace

import numpy as np
import pandas as pd

from experiments.phase_c import eval_harness


class FakeVectorizer:
    def transform(self, values):
        return np.asarray([[len(value)] for value in values])


class FakeEstimator:
    classes_ = np.asarray([0, 1])

    def predict_proba(self, values):
        return np.asarray([[0.25, 0.75] if row[0] else [0.75, 0.25] for row in values])


def test_score_reports_fixed_ensemble_metrics(monkeypatch):
    frame = pd.DataFrame(
        {"title": ["a", "b"], "text": ["first", "second"], "label": [1, 0], "source": ["x", "x"]}
    )
    monkeypatch.setattr(eval_harness, "preprocess_batch", lambda batch, light=True: ["x", ""])
    loaded = SimpleNamespace(vectorizer=FakeVectorizer(), models={"one": FakeEstimator()})
    result = eval_harness.score(frame, loaded)
    assert result["rows"] == 2
    assert result["accuracy"] == 1.0
    assert 0 <= result["balanced_accuracy"] <= 1
    assert result["roc_auc"] is not None


def test_result_markdown_records_source_and_reproduction(tmp_path):
    results = [
        {
            "dataset": "synthetic",
            "filter_stats": {},
            "pre_cap_counts": {},
            "light_spacy_check": {"status": "OK"},
            "groups": [
                {
                    "dataset": "synthetic",
                    "source": "source-a",
                    "rows": 2,
                    "accuracy": 1.0,
                    "balanced_accuracy": 1.0,
                    "roc_auc": 1.0,
                    "low_confidence_fraction": 0.0,
                }
            ],
        }
    ]
    eval_harness.result_markdown(results, tmp_path)
    report = (tmp_path / "RESULTS.md").read_text(encoding="utf-8")
    assert "source-a" in report
    assert "--evaluate --dataset synthetic" in report
