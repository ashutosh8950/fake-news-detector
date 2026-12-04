import json

import pytest
from fastapi.testclient import TestClient

import routers.api as api
from app import app


@pytest.fixture(autouse=True)
def reset_metrics():
    original = {
        "total": api._metrics["total"],
        "fake": api._metrics["fake"],
        "real": api._metrics["real"],
        "abstained": api._metrics["abstained"],
        "confidence_sum": api._metrics["confidence_sum"],
        "fact_check_requests": api._metrics["fact_check_requests"],
        "fact_check_cards": api._metrics["fact_check_cards"],
        "fact_check_reasons": dict(api._metrics["fact_check_reasons"]),
        "latencies_ms": list(api._metrics["latencies_ms"]),
    }
    api._metrics["total"] = 0
    api._metrics["fake"] = 0
    api._metrics["real"] = 0
    api._metrics["abstained"] = 0
    api._metrics["confidence_sum"] = 0.0
    api._metrics["fact_check_requests"] = 0
    api._metrics["fact_check_cards"] = 0
    api._metrics["fact_check_reasons"] = {
        "no_matches": 0,
        "no_relevant_matches": 0,
        "timeout": 0,
        "http_*": 0,
        "error": 0,
        "no_api_key": 0,
        "parse_error": 0,
        "no_claims": 0,
        "results": 0,
        "other": 0,
    }
    api._metrics["latencies_ms"].clear()
    yield
    for key, value in original.items():
        if key == "latencies_ms":
            api._metrics[key].clear()
            api._metrics[key].extend(value)
        else:
            api._metrics[key] = value


def test_fact_check_outcomes_and_bounded_latency_are_aggregate_only():
    secret_text = "UNIQUE_USER_ARTICLE_SECRET"
    outcomes = [
        {"results": [], "reason": "no_matches"},
        {"results": [], "reason": "no_relevant_matches"},
        {"results": [], "reason": "timeout"},
        {"results": [], "reason": "http_503"},
        {"results": [], "reason": "error"},
        {"results": [], "reason": "no_api_key"},
        {"results": [], "reason": "parse_error"},
        {"results": [], "reason": "no_claims"},
        {"results": [], "reason": "unexpected_reason"},
        {"results": [{"claim_text": secret_text}]},
    ]
    for outcome in outcomes:
        api._record_fact_check(outcome)
    api._metrics["latencies_ms"].extend(range(250))

    assert api._metrics["fact_check_requests"] == len(outcomes)
    assert api._metrics["fact_check_cards"] == 1
    assert api._metrics["fact_check_reasons"]["http_*"] == 1
    assert api._metrics["fact_check_reasons"]["results"] == 1
    assert sum(api._metrics["fact_check_reasons"].values()) == len(outcomes)
    assert api._metrics["fact_check_reasons"]["other"] == 1
    assert len(api._metrics["latencies_ms"]) == 200
    payload = json.dumps(api._metrics, default=list)
    assert secret_text not in payload
    assert "claim_text" not in payload


def test_metrics_endpoint_contains_no_text_or_key(monkeypatch):
    monkeypatch.setattr(api, "METRICS_ACCESS_TOKEN", "metrics-secret")
    api._record_fact_check({"results": [], "reason": "no_matches"})
    client = TestClient(app)
    response = client.get(
        "/metrics",
        headers={"Authorization": "Bearer metrics-secret"},
    )
    assert response.status_code == 200
    body = response.text
    assert "metrics-secret" not in body
    assert "claim_text" not in body
    assert "text" not in body
    assert "fact_check_requests" in body
