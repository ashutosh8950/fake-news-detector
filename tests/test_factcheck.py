import time
from unittest.mock import Mock

import pytest
import requests

import factcheck


def setup_function():
    factcheck._cache_clear()
    factcheck._last_request_at = 0.0


def response(claims, status=200):
    item = Mock(status_code=status)
    item.json.return_value = {"claims": claims}
    return item


def review(claim_text, publisher="Full Fact", rating="False"):
    return {
        "text": claim_text,
        "claimReview": [
            {
                "publisher": {"name": publisher},
                "textualRating": rating,
                "url": "https://example.test/review",
                "reviewDate": "2025-01-01",
            }
        ],
    }


def test_no_api_key():
    assert factcheck.search_factchecks("A claim")["reason"] == "no_api_key"


def test_no_claims(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "secret-key")
    monkeypatch.setattr(factcheck, "extract_claims", lambda text, max_claims=3: [])
    assert factcheck.fact_checks_for_request("No claim-like sentence")["reason"] == "no_claims"


def test_alphanumeric_tokens_stay_intact():
    queries = factcheck.build_queries("5G and COVID-19 vaccines affected H1N1 research in India")
    keyword_query = next(query for query in queries if query.split()[:2] == ["5G", "COVID-19"])
    assert "5" not in keyword_query.split()
    assert "G" not in keyword_query.split()


def test_headline_noise_is_removed_and_natural_phrase_keeps_order():
    queries = factcheck.build_queries("BREAKING: Scientists Confirm 5G Towers Spread COVID-19")

    assert queries[0] == "Scientists Confirm 5G Towers Spread COVID-19"
    assert "BREAKING" not in queries[0]
    assert "5G COVID-19" in queries


def test_first_two_queries_empty_third_succeeds(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "secret-key")
    monkeypatch.setattr(
        factcheck, "build_queries", lambda claim: ["5G coronavirus towers", "5G coronavirus", "5G"]
    )
    get = Mock(
        side_effect=[
            response([]),
            response([]),
            response([review("5G coronavirus causes illness")]),
        ]
    )
    monkeypatch.setattr(factcheck.requests, "get", get)
    result = factcheck.search_factchecks("5G coronavirus towers spread illness")
    assert result["query_used"] == "5G"
    assert result["queries_tried"] == ["5G coronavirus towers", "5G coronavirus", "5G"]
    assert result["results"][0]["claim_text"] == "5G coronavirus causes illness"
    assert get.call_count == 3


def test_all_queries_empty_returns_no_matches_and_queries_tried(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "secret-key")
    monkeypatch.setattr(
        factcheck, "build_queries", lambda claim: ["5G towers", "5G", "coronavirus"]
    )
    monkeypatch.setattr(factcheck.requests, "get", Mock(return_value=response([])))
    result = factcheck.search_factchecks("A claim")
    assert result["reason"] == "no_matches"
    assert result["query_used"] is None
    assert result["queries_tried"] == ["5G towers", "5G", "coronavirus"]


def test_timeout_midway(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "secret-key")
    monkeypatch.setattr(
        factcheck, "build_queries", lambda claim: ["5G towers", "5G", "coronavirus"]
    )
    get = Mock(
        side_effect=[response([]), requests.Timeout("secret-key"), requests.Timeout("secret-key")]
    )
    monkeypatch.setattr(factcheck.requests, "get", get)
    result = factcheck.search_factchecks("A claim")
    assert result["reason"] == "timeout"
    assert result["queries_tried"] == ["5G towers", "5G"]


def test_http_and_parse_reasons(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "secret-key")
    monkeypatch.setattr(factcheck, "build_queries", lambda claim: ["claim"])
    monkeypatch.setattr(factcheck.requests, "get", Mock(return_value=response([], status=403)))
    assert factcheck.search_factchecks("A claim")["reason"] == "http_403"
    setup_function()
    malformed = Mock(status_code=200)
    malformed.json.side_effect = ValueError("bad")
    monkeypatch.setattr(factcheck.requests, "get", Mock(return_value=malformed))
    assert factcheck.search_factchecks("A claim")["reason"] == "parse_error"


def test_overlap_filter_keeps_top_three_if_all_overlap_zero():
    items = [
        review("unrelated one"),
        review("unrelated two"),
        review("unrelated three"),
        review("unrelated four"),
    ]
    ranked = factcheck._rank_reviews(items, "5G coronavirus")
    assert len(ranked) == 4
    assert factcheck._filter_relevant(ranked, "5G coronavirus") == []


def test_full_claim_fallback_skipped_over_100_chars():
    claim = "5G " + ("coronavirus words " * 20)
    assert len(claim) > 100
    assert claim not in factcheck.build_queries(claim)


def test_rbi_entity_only_results_are_rejected(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "secret-key")
    monkeypatch.setattr(factcheck, "build_queries", lambda claim: ["RBI repo rate unchanged"])
    get = Mock(return_value=response([
        review("RBI will soon issue a new 5000 note"),
        review("RBI is closing down nine commercial banks"),
    ]))
    monkeypatch.setattr(factcheck.requests, "get", get)
    result = factcheck.search_factchecks(
        "The Reserve Bank of India kept the repo rate unchanged at its latest policy meeting."
    )
    assert result["results"] == []
    assert result["reason"] == "no_relevant_matches"
    assert result["match_note"] == "No closely matching fact-checks found."


def test_5g_and_covid_aliases_provide_relevance(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "secret-key")
    monkeypatch.setattr(factcheck, "build_queries", lambda claim: ["5G coronavirus"])
    monkeypatch.setattr(
        factcheck.requests,
        "get",
        Mock(return_value=response([review("5G mast component has part labelled COV 19")])),
    )
    result = factcheck.search_factchecks("5G towers spread coronavirus")
    assert result["results"][0]["relevance"] == "weak"
    assert {"5g", "coronavirus"}.issubset(result["results"][0]["matched_terms"])


def test_general_entity_overlap_does_not_match_resignation_claims(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "secret-key")
    claim = (
        "The Federal Reserve left its benchmark interest rate unchanged, and Chair "
        "Jerome Powell said inflation had eased."
    )
    items = [
        review(
            "An image authentically depicts a resignation letter from Jerome Powell, "
            "the chair of the Federal Reserve Board."
        ),
        review("A letter shows Jerome Powell resigning as Fed chair"),
        review("A video shows Jerome Powell resigning in an expletive-filled speech"),
    ]
    monkeypatch.setattr(factcheck.requests, "get", Mock(return_value=response(items)))

    result = factcheck.search_factchecks(claim)

    assert result["results"] == []
    assert result["reason"] == "no_relevant_matches"


def test_different_entity_name_alone_is_rejected(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "secret-key")
    claim = "Narendra Modi announced a new tax on rice exports"
    item = review("Narendra Modi will ban all rice imports from Pakistan")
    monkeypatch.setattr(factcheck.requests, "get", Mock(return_value=response([item])))

    result = factcheck.search_factchecks(claim)

    assert result["results"] == []
    assert result["reason"] == "no_relevant_matches"


def test_spacy_unavailable_fallback_never_labels_strong(monkeypatch):
    monkeypatch.setattr(factcheck, "_get_nlp", Mock(side_effect=OSError("model unavailable")))
    result = factcheck._filter_relevant(
        [{"claim_text": "5G coronavirus towers"}], "5G coronavirus towers spread"
    )

    assert result[0]["relevance"] == "weak"
    assert result[0]["matched_terms"] == ["5g", "coronavirus", "towers"]


def test_normal_hit_rating_and_next_page(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "secret-key")
    monkeypatch.setattr(factcheck, "build_queries", lambda claim: ["5G coronavirus"])
    long_rating = "This is not true. There is no evidence that " + ("x " * 150)
    payload = [
        review("5G coronavirus causes illness", "Full Fact", long_rating),
        review("5G coronavirus is false", "Alt News", "False"),
        review("football match result", "Other"),
    ]
    item = response(payload)
    item.json.return_value["nextPageToken"] = "ignored"
    monkeypatch.setattr(factcheck.requests, "get", Mock(return_value=item))
    result = factcheck.search_factchecks("5G coronavirus spread through towers")
    assert len(result["results"]) == 2
    assert result["results"][0]["textual_rating"] == long_rating[:200]
    assert "rating" not in result["results"][0]
    assert result["results"][1]["publisher"] == "Alt News"


def test_key_is_not_logged_or_returned(monkeypatch):
    secret = "super-secret-api-key"
    monkeypatch.setenv("FACTCHECK_API_KEY", secret)
    monkeypatch.setattr(factcheck, "build_queries", lambda claim: ["5G coronavirus"])
    monkeypatch.setattr(
        factcheck.requests, "get", Mock(side_effect=requests.RequestException(secret))
    )
    logger = Mock()
    monkeypatch.setattr(factcheck, "logger", logger)
    result = factcheck.search_factchecks("A claim")
    assert secret not in repr(result)
    assert secret not in repr(logger.mock_calls)


def test_transient_timeout_is_not_cached_then_later_request_goes_live(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "secret-key")
    monkeypatch.setattr(factcheck, "build_queries", lambda claim: ["5G coronavirus"])
    success = response([review("5G coronavirus causes illness")])
    get = Mock(side_effect=[requests.Timeout("temporary"), requests.Timeout("temporary"), success])
    monkeypatch.setattr(factcheck.requests, "get", get)

    first = factcheck.search_factchecks("5G coronavirus towers spread illness")
    second = factcheck.search_factchecks("5G coronavirus towers spread illness")

    assert first["reason"] == "timeout"
    assert second["results"]
    assert get.call_count == 3


def test_http_200_result_is_reused_within_ttl(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "secret-key")
    payload = response([review("5G coronavirus causes illness")])
    get = Mock(return_value=payload)
    monkeypatch.setattr(factcheck.requests, "get", get)

    first = factcheck._search_query_cached("5G coronavirus", "secret-key")
    second = factcheck._search_query_cached("5G coronavirus", "secret-key")

    assert first["cache_hit"] is False
    assert second["cache_hit"] is True
    assert get.call_count == 1


def test_collection_waits_for_later_claim_result(monkeypatch):
    monkeypatch.setenv("FACTCHECK_API_KEY", "secret-key")
    monkeypatch.setattr(factcheck, "extract_claims", lambda text, max_claims=3: ["first", "second"])

    def outcome(claim):
        if claim == "first":
            time.sleep(0.03)
            return factcheck._empty("no_matches", [claim])
        time.sleep(0.005)
        return {
            "results": [{"claim_text": "second result", "review_url": "https://example.test/2"}],
            "query_used": claim,
            "queries_tried": [claim],
        }

    monkeypatch.setattr(factcheck, "search_factchecks", outcome)
    result = factcheck.fact_checks_for_request("synthetic request")

    assert result["results"][0]["claim_text"] == "second result"


@pytest.mark.parametrize(
    ("reasons", "expected"),
    [
        (["parse_error", "error", "http_503", "timeout"], "timeout"),
        (["parse_error", "error", "http_503"], "http_503"),
        (["parse_error", "error"], "error"),
        (["parse_error"], "parse_error"),
    ],
)
def test_transport_reason_priority(monkeypatch, reasons, expected):
    monkeypatch.setenv("FACTCHECK_API_KEY", "secret-key")
    monkeypatch.setattr(
        factcheck, "extract_claims", lambda text, max_claims=3: [f"claim-{i}" for i in range(len(reasons))]
    )
    monkeypatch.setattr(
        factcheck,
        "search_factchecks",
        lambda claim: factcheck._empty(reasons[int(claim.rsplit("-", 1)[1])], [claim]),
    )

    result = factcheck.fact_checks_for_request("synthetic request")

    assert result["reason"] == expected
