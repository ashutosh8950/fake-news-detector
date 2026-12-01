from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app import app
from routers.api import limiter


@pytest.fixture
def client():
    limiter.reset()
    with TestClient(app) as test_client:
        yield test_client
    limiter.reset()


def _payload(include=False):
    return {
        "title": "Government approves a new policy",
        "text": "The government approved a new policy in 2025 and officials announced the change.",
        "include_fact_checks": include,
    }


def test_analyze_fact_checks_flag_off_is_empty(client):
    with (
        patch("routers.api.predictor.loaded", True),
        patch(
            "routers.api.predictor.predict",
            return_value={
                "ensemble_is_fake": False,
                "ensemble_label": "REAL NEWS",
                "overall_confidence": 90.0,
                "fake_votes": 0,
                "real_votes": 5,
                "total_models": 5,
                "models": {},
                "processed_length": 50,
                "processing_time_ms": 1.0,
            },
        ),
        patch("routers.api.fact_checks_for_request") as lookup,
    ):
        response = client.post("/analyze", json=_payload())
    assert response.status_code == 200
    assert response.json()["fact_checks"] == []
    lookup.assert_not_called()


def test_analyze_fact_checks_flag_on_hit(client):
    hit = {"results": [{"claim_text": "The government approved a new policy."}]}
    with (
        patch("routers.api.predictor.loaded", True),
        patch(
            "routers.api.predictor.predict",
            return_value={
                "ensemble_is_fake": False,
                "ensemble_label": "REAL NEWS",
                "overall_confidence": 90.0,
                "fake_votes": 0,
                "real_votes": 5,
                "total_models": 5,
                "models": {},
                "processed_length": 50,
                "processing_time_ms": 1.0,
            },
        ),
        patch("routers.api.fact_checks_for_request", return_value=hit),
    ):
        response = client.post("/analyze", json=_payload(True))
    assert response.status_code == 200
    assert response.json()["fact_checks"] == hit


def test_deep_contract_still_works(client):
    with (
        patch("routers.api.distilbert_predictor.loaded", True),
        patch(
            "routers.api.distilbert_predictor.predict_distilbert",
            return_value={"label": "REAL", "confidence": 88.0},
        ),
        patch("routers.api.fact_checks_for_text", return_value=[]),
    ):
        response = client.post("/analyze/deep", json=_payload())
    assert response.status_code == 200
    assert response.json()["label"] == "REAL"
    assert response.json()["fact_checks"] == []
