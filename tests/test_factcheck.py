from unittest.mock import Mock

import requests

import factcheck


def setup_function():
    factcheck._search_query_cached.cache_clear()
    factcheck._last_request_at = 0.0


def test_no_api_key():
    assert factcheck.search_factchecks("A claim")["reason"] == "no_api_key"


def test_no_claims(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "secret-key")
    monkeypatch.setattr(factcheck, "extract_claims", lambda text, max_claims=3: [])
    result = factcheck.fact_checks_for_request("No claim-like sentence")
    assert result["reason"] == "no_claims"


def test_timeout(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "secret-key")
    monkeypatch.setattr(factcheck, "condense_claim", lambda claim: "5G coronavirus")
    monkeypatch.setattr(factcheck.requests, "get", Mock(side_effect=requests.Timeout("secret-key")))
    result = factcheck.search_factchecks("A claim about 5G coronavirus")
    assert result["reason"] == "timeout"


def test_http_status(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "secret-key")
    response = Mock(status_code=403)
    monkeypatch.setattr(factcheck.requests, "get", Mock(return_value=response))
    assert factcheck.search_factchecks("A claim")["reason"] == "http_403"


def test_parse_error(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "secret-key")
    response = Mock(status_code=200)
    response.json.side_effect = ValueError("secret-key malformed")
    monkeypatch.setattr(factcheck.requests, "get", Mock(return_value=response))
    assert factcheck.search_factchecks("A claim")["reason"] == "parse_error"


def test_no_matches_and_full_claim_fallback(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "secret-key")
    monkeypatch.setattr(factcheck, "condense_claim", lambda claim: "5G coronavirus")
    empty = Mock(status_code=200)
    empty.json.return_value = {"claims": []}
    hit = Mock(status_code=200)
    hit.json.return_value = {
        "claims": [{"text": "5G coronavirus causes illness", "claimReview": []}]
    }
    get = Mock(side_effect=[empty, hit])
    monkeypatch.setattr(factcheck.requests, "get", get)
    assert factcheck.search_factchecks("The full 5G coronavirus claim")["reason"] == "no_matches"
    assert get.call_count == 2


def test_normal_hit_ranks_matches_truncates_rating_and_ignores_next_page(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "secret-key")
    monkeypatch.setattr(factcheck, "condense_claim", lambda claim: "5G coronavirus")
    response = Mock(status_code=200)
    long_rating = "This is not true. There is no evidence that " + ("x " * 150)
    response.json.return_value = {
        "claims": [
            {
                "text": "5G coronavirus causes illness",
                "claimReview": [
                    {
                        "publisher": {"name": "Full Fact"},
                        "textualRating": long_rating,
                        "url": "https://fullfact.test/1",
                        "reviewDate": "2020-01-01",
                    }
                ],
            },
            {
                "text": "5G coronavirus is not linked to disease",
                "claimReview": [
                    {
                        "publisher": {"name": "Alt News"},
                        "textualRating": "False",
                        "url": "https://altnews.test/1",
                        "reviewDate": "2020-02-02",
                    }
                ],
            },
            {"text": "Unrelated football claim", "claimReview": [{"publisher": {"name": "Other"}}]},
        ],
        "nextPageToken": "must-be-ignored",
    }
    monkeypatch.setattr(factcheck.requests, "get", Mock(return_value=response))
    result = factcheck.search_factchecks("The user sentence")
    assert len(result["results"]) == 2
    assert result["results"][0]["claim_text"] == "5G coronavirus causes illness"
    assert result["results"][0]["textual_rating"] == long_rating[:200]
    assert "rating" not in result["results"][0]
    assert result["results"][1]["publisher"] == "Alt News"
    assert "match_note" in result


def test_key_is_not_logged_or_returned(monkeypatch):
    secret = "super-secret-api-key"
    monkeypatch.setenv("FACTCHECK_API_KEY", secret)
    monkeypatch.setattr(factcheck, "condense_claim", lambda claim: "5G coronavirus")
    error = requests.RequestException(f"request failed with {secret}")
    monkeypatch.setattr(factcheck.requests, "get", Mock(side_effect=error))
    logger = Mock()
    monkeypatch.setattr(factcheck, "logger", logger)
    result = factcheck.search_factchecks("A claim")
    assert secret not in repr(result)
    assert secret not in repr(logger.mock_calls)


def test_error_reason(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "secret-key")
    monkeypatch.setattr(factcheck, "extract_claims", Mock(side_effect=RuntimeError("boom")))
    assert factcheck.fact_checks_for_request("A claim")["reason"] == "error"


def test_extract_claims_skips_question_and_short_text(monkeypatch):
    fake_nlp = Mock(return_value=Mock(ents=[]))
    monkeypatch.setattr(factcheck, "_get_nlp", lambda: fake_nlp)
    claims = factcheck.extract_claims(
        "Is this true? India has 1.4 billion people today. Too short."
    )
    assert claims == ["India has 1.4 billion people today."]
