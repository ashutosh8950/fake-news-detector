import json

from experiments.phase_d2.factcheck_benchmark import (
    evaluate_rows,
    summarize,
    wilson_interval,
    write_local_rows,
)


def test_rates_ci_and_transport_exclusion():
    rows = [
        {"id": "f1", "label": "false_claim", "reason": "results", "relevant_cards": 1, "elapsed_ms": 10},
        {"id": "f2", "label": "false_claim", "reason": "no_matches", "relevant_cards": 0, "elapsed_ms": 20},
        {"id": "f3", "label": "false_claim", "reason": "timeout", "relevant_cards": 0, "elapsed_ms": 30},
        {"id": "r1", "label": "real", "reason": "results", "relevant_cards": 1, "elapsed_ms": 40},
        {"id": "r2", "label": "real", "reason": "no_relevant_matches", "relevant_cards": 0, "elapsed_ms": 50},
        {"id": "r3", "label": "real", "reason": "http_503", "relevant_cards": 0, "elapsed_ms": 60},
    ]

    result = summarize(rows)

    assert result["coverage_false_claim"]["rate"] == 0.5
    assert result["false_match_rate_real"]["rate"] == 0.5
    assert result["coverage_false_claim"]["transport_failures_excluded"] == 1
    assert result["transport_failures"]["count"] == 2
    assert result["abstain_rate"]["false_claim"]["rate"] == 0.5
    assert result["abstain_rate"]["real"]["rate"] == 0.5
    assert result["coverage_false_claim"]["wilson_95_ci"] == wilson_interval(1, 2)


def test_output_files_never_contain_fixture_text(tmp_path):
    secret_text = "UNIQUE SYNTHETIC CLAIM TEXT MUST NOT LEAK"
    rows = [{"id": "f1", "text": secret_text, "label": "false_claim"}]

    evaluated = evaluate_rows(
        rows,
        search=lambda text: {"results": [{"relevance": "weak"}], "queries_tried": ["q"]},
        sleep_seconds=0,
    )
    local_path = tmp_path / "local_rows.csv"
    results_path = tmp_path / "results.json"
    write_local_rows(local_path, evaluated)
    results_path.write_text(json.dumps(summarize(evaluated)), encoding="utf-8")

    assert secret_text not in local_path.read_text(encoding="utf-8")
    assert secret_text not in results_path.read_text(encoding="utf-8")


def test_no_api_key_status_is_not_run():
    result = summarize([{"id": "f1", "label": "false_claim", "reason": "no_api_key", "relevant_cards": 0, "elapsed_ms": 0}])

    assert result["status"] == "NOT RUN"
    assert result["reason"] == "no_api_key"


def test_parse_error_is_excluded_from_rates_and_counted_as_transport():
    rows = [
        {"id": "f1", "label": "false_claim", "reason": "results", "relevant_cards": 1, "elapsed_ms": 10},
        {"id": "f2", "label": "false_claim", "reason": "parse_error", "relevant_cards": 0, "elapsed_ms": 20},
    ]

    result = summarize(rows)

    assert result["coverage_false_claim"]["rate"] == 1.0
    assert result["coverage_false_claim"]["eligible"] == 1
    assert result["coverage_false_claim"]["transport_failures_excluded"] == 1
    assert result["transport_failures"] == {"count": 1, "by_reason": {"parse_error": 1}}


def test_subgroup_card_and_top_relevance_rates():
    rows = [
        {"id": "f1", "label": "false_claim", "subgroup": "false_claim", "reason": "results", "relevant_cards": 1, "top_relevance": "strong", "elapsed_ms": 0},
        {"id": "f2", "label": "false_claim", "subgroup": "false_claim", "reason": "results", "relevant_cards": 1, "top_relevance": "weak", "elapsed_ms": 0},
        {"id": "n1", "label": "real", "subgroup": "real_news", "reason": "no_matches", "relevant_cards": 0, "top_relevance": "", "elapsed_ms": 0},
        {"id": "n2", "label": "real", "subgroup": "real_news", "reason": "results", "relevant_cards": 1, "top_relevance": "weak", "elapsed_ms": 0},
        {"id": "t1", "label": "real", "subgroup": "real_rated_true", "reason": "results", "relevant_cards": 1, "top_relevance": "strong", "elapsed_ms": 0},
    ]

    result = summarize(rows)["subgroup_rates"]

    assert result["false_claim"]["card_rate"]["rate"] == 1.0
    assert result["false_claim"]["top_card_relevance"]["strong"]["rate"] == 0.5
    assert result["false_claim"]["top_card_relevance"]["weak"]["rate"] == 0.5
    assert result["real_news"]["card_rate"]["rate"] == 0.5
    assert result["real_news"]["top_card_relevance"]["weak"]["rate"] == 1.0
    assert result["real_rated_true"]["card_rate"]["rate"] == 1.0
    assert result["real_rated_true"]["top_card_relevance"]["strong"]["rate"] == 1.0


def test_local_output_contains_subgroup_but_not_input_text(tmp_path):
    secret_text = "ANOTHER UNIQUE SYNTHETIC CLAIM THAT MUST NOT LEAK"
    rows = [{"id": "n1", "text": secret_text, "label": "real", "notes": "news excerpt; science"}]

    evaluated = evaluate_rows(
        rows,
        search=lambda text: {"results": [{"relevance": "weak"}], "queries_tried": ["q"]},
        sleep_seconds=0,
    )
    local_path = tmp_path / "local_rows.csv"
    write_local_rows(local_path, evaluated)

    output = local_path.read_text(encoding="utf-8")
    assert "real_news" in output
    assert secret_text not in output
