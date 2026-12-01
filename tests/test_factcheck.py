from unittest.mock import Mock

import requests

import factcheck


def setup_function():
    factcheck._search_factchecks_cached.cache_clear()
    factcheck._last_request_at = 0.0


def test_no_api_key(monkeypatch):
    monkeypatch.delenv("FACTCHECK_API_KEY", raising=False)
    assert factcheck.search_factchecks("A claim") == {"results": [], "reason": "no_api_key"}


def test_timeout_retries_once(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "test-key")
    get = Mock(side_effect=requests.Timeout())
    monkeypatch.setattr(factcheck.requests, "get", get)
    assert factcheck.search_factchecks("A timeout claim")["reason"] == "timeout"
    assert get.call_count == 2


def test_empty_result(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "test-key")
    response = Mock()
    response.json.return_value = {}
    monkeypatch.setattr(factcheck.requests, "get", Mock(return_value=response))
    assert factcheck.search_factchecks("No matching review") == {"results": []}


def test_malformed_json(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "test-key")
    response = Mock()
    response.json.side_effect = ValueError("bad json")
    monkeypatch.setattr(factcheck.requests, "get", Mock(return_value=response))
    assert (
        factcheck.search_factchecks("Malformed response")["reason"]
        == "malformed_or_failed_response"
    )


def test_normal_hit_returns_original_fields_only(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "test-key")
    response = Mock()
    response.json.return_value = {
        "claims": [
            {
                "claimReview": [
                    {
                        "publisher": {"name": "Example Check"},
                        "textualRating": "False",
                        "url": "https://example.test/review",
                        "reviewDate": "2025-01-02",
                        "extra": "ignored",
                    }
                ]
            }
        ]
    }
    monkeypatch.setattr(factcheck.requests, "get", Mock(return_value=response))
    result = factcheck.search_factchecks("The original claim")
    assert result == {
        "results": [
            {
                "claim_text": "The original claim",
                "publisher": "Example Check",
                "rating": "False",
                "review_url": "https://example.test/review",
                "review_date": "2025-01-02",
            }
        ]
    }


def test_extract_claims_skips_question_and_short_text(monkeypatch):
    monkeypatch.setattr(factcheck, "_get_nlp", lambda: Mock(return_value=Mock(ents=[])))
    claims = factcheck.extract_claims(
        "Is this true? India has 1.4 billion people today. Too short."
    )
    assert claims == ["India has 1.4 billion people today."]


def test_request_wrapper_reports_no_claims(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "test-key")
    monkeypatch.setattr(factcheck, "extract_claims", lambda text, max_claims=3: [])
    assert factcheck.fact_checks_for_request("No claims here") == {
        "results": [],
        "reason": "no_claims",
    }


def test_request_wrapper_reports_timeout(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "test-key")
    monkeypatch.setattr(factcheck, "extract_claims", lambda text, max_claims=3: ["A claim"])
    monkeypatch.setattr(
        factcheck, "search_factchecks", lambda claim: (_ for _ in ()).throw(TimeoutError())
    )
    assert factcheck.fact_checks_for_request("A claim") == {"results": [], "reason": "timeout"}
