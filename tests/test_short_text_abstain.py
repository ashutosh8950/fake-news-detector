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


def _prediction():
    return {
        "ensemble_is_fake": True,
        "ensemble_label": "FAKE NEWS",
        "overall_confidence": 88.0,
        "fake_votes": 4,
        "real_votes": 1,
        "total_models": 5,
        "models": {},
        "processed_length": 10,
        "processing_time_ms": 1.0,
    }


def _request(title: str, text: str, include_fact_checks: bool = False):
    return {
        "title": title,
        "text": text,
        "include_fact_checks": include_fact_checks,
    }


def test_99_words_abstains_and_100_words_is_reliable(client):
    with patch("routers.api.predictor.loaded", True), patch(
        "routers.api.predictor.predict", return_value=_prediction()
    ):
        short = client.post("/analyze", json=_request("", "word " * 99))
        boundary = client.post("/analyze", json=_request("", "word " * 100))

    assert short.status_code == 200
    assert short.json()["style_score_reliable"] is False
    assert short.json()["word_count"] == 99
    assert boundary.status_code == 200
    assert boundary.json()["style_score_reliable"] is True
    assert boundary.json()["word_count"] == 100


def test_headline_words_count_toward_threshold(client):
    with patch("routers.api.predictor.loaded", True), patch(
        "routers.api.predictor.predict", return_value=_prediction()
    ):
        response = client.post("/analyze", json=_request("headline", "word " * 99))

    assert response.json()["style_score_reliable"] is True
    assert response.json()["word_count"] == 100


def test_style_min_words_environment_override(client, monkeypatch):
    monkeypatch.setenv("STYLE_MIN_WORDS", "3")
    with patch("routers.api.predictor.loaded", True), patch(
        "routers.api.predictor.predict", return_value=_prediction()
    ):
        response = client.post("/analyze", json=_request("", "one factual statement"))

    assert response.json()["style_score_reliable"] is True
    assert response.json()["word_count"] == 3
    assert response.json()["style_min_words"] == 3


def test_short_response_keeps_existing_fields_and_fact_checks(client):
    hit = {"results": [{"claim_text": "A matched claim"}]}
    with (
        patch("routers.api.predictor.loaded", True),
        patch("routers.api.predictor.predict", return_value=_prediction()),
        patch("routers.api.fact_checks_for_request", return_value=hit) as lookup,
    ):
        response = client.post(
            "/analyze", json=_request("", "This is a short claim.", include_fact_checks=True)
        )

    data = response.json()
    assert response.status_code == 200
    assert data["ensemble_label"] == "FAKE NEWS"
    assert data["overall_confidence"] == 88.0
    assert data["style_score_reliable"] is False
    assert data["style_score_note"] == "Too short for a reliable style score"
    assert data["style_min_words"] == 100
    assert data["fact_checks"] == hit
    lookup.assert_called_once()


def test_style_explanation_is_present_only_for_reliable_text(client):
    explanation = {
        "fake": [{"term": "shocking", "direction": "fake", "relative_weight": 0.4}],
        "real": [{"term": "said", "direction": "real", "relative_weight": 0.6}],
    }
    with (
        patch("routers.api.predictor.loaded", True),
        patch("routers.api.predictor.predict", return_value=_prediction()),
        patch("routers.api.predictor.explain_style", return_value=explanation) as explain,
    ):
        short = client.post("/analyze", json=_request("", "word " * 99))
        long = client.post("/analyze", json=_request("", "word " * 100))

    assert "style_explanation" not in short.json()
    assert long.json()["style_explanation"] == explanation
    explain.assert_called_once_with(title="", text=("word " * 100).strip())
