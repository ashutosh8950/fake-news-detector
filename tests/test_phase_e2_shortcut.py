import pytest

from experiments.phase_e2.shortcut_test import (
    evaluate_rows,
    summarize,
    write_local_rows,
    write_report,
    write_results,
)


def _predict(text):
    return {"ensemble": 0.7 if "Reuters" in text else 0.5, "lr": 0.8 if "Reuters" in text else 0.4}


def test_mocked_aggregation_and_bootstrap_are_reproducible():
    rows = [
        {"id": "f1", "text": "synthetic fake", "label": "false_claim", "notes": ""},
        {"id": "n1", "text": "synthetic news", "label": "real", "notes": "news excerpt; science"},
        {"id": "t1", "text": "synthetic rated", "label": "real", "notes": "rated true"},
    ]
    evaluated = evaluate_rows(rows, _predict)
    result = summarize(evaluated)

    assert result["groups"]["false_claim"]["n"] == 1
    assert result["groups"]["false_claim"]["prefix"]["reuters_vs_original"]["ensemble"]["probability"]["mean_change"] == pytest.approx(0.2)
    assert result["groups"]["real_news"]["n"] == 1
    assert len(result["groups"]["real_rated_true"]["suffix"]["featured_vs_original"]["ensemble"]["probability"]["bootstrap_95_ci"]) == 2
    assert summarize(evaluated) == result


def test_local_output_contains_ids_and_metrics_but_not_input_text(tmp_path):
    secret = "UNIQUE SYNTHETIC ARTICLE TEXT MUST NOT LEAK"
    rows = [{"id": "f1", "text": secret, "label": "false_claim", "notes": ""}]
    evaluated = evaluate_rows(rows, _predict)
    output = tmp_path / "local_rows.csv"
    write_local_rows(output, evaluated)
    result = tmp_path / "results.json"
    report = tmp_path / "RESULTS.md"
    aggregate = summarize(evaluated)
    write_results(result, aggregate)
    write_report(report, aggregate)

    content = output.read_text(encoding="utf-8")
    assert "f1" in content
    assert "ensemble_original" in content
    assert secret not in content
    assert secret not in result.read_text(encoding="utf-8")
    assert secret not in report.read_text(encoding="utf-8")
