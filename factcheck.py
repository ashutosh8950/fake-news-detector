"""Optional, read-only lookup of existing fact checks via Google's API."""

from __future__ import annotations

import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import lru_cache
from typing import Any

import requests
from loguru import logger

API_URL = "https://factchecktools.googleapis.com/v1alpha1/claims:search"
TIMEOUT_SECONDS = 5
REQUEST_BUDGET_SECONDS = 5.8
MIN_REQUEST_INTERVAL = 0.05
MATCH_NOTE = "These are existing fact-checks of similar claims, not a verification of your text."
NO_RELEVANT_NOTE = "No closely matching fact-checks found."
STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "by", "for", "from", "has",
    "have", "in", "is", "it", "its", "of", "on", "or", "that", "the", "their", "this",
    "to", "was", "were", "will", "with", "would",
}
ENTITY_LABELS = {"PERSON", "ORG", "GPE", "NORP", "FAC", "LOC", "EVENT"}
ROLE_WORDS = {
    "chair",
    "minister",
    "president",
    "prime",
    "senator",
    "governor",
    "secretary",
    "director",
    "commissioner",
    "dr",
}
COVID_ALIASES = {"covid", "covid-19", "coronavirus", "sars-cov-2"}
QUERY_NOISE_WORDS = {
    "breaking",
    "just",
    "watch",
    "exclusive",
    "alert",
    "leaked",
    "shocking",
    "viral",
}
_rate_lock = threading.Lock()
_last_request_at = 0.0
_nlp: Any = None


def _sentence_candidates(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part.strip()]


def _get_nlp() -> Any:
    global _nlp
    if _nlp is None:
        import spacy

        _nlp = spacy.load("en_core_web_sm", disable=["parser"])
    return _nlp


def extract_claims(text: str, max_claims: int = 3) -> list[str]:
    """Return the most claim-like sentences, preserving their original text."""
    scored: list[tuple[int, int, str]] = []
    assertive = re.compile(
        r"\b(is|are|was|were|has|have|had|will|can|cannot|causes|caused|means|shows|proves|banned|approved|won|lost|increased|decreased)\b",
        re.IGNORECASE,
    )
    try:
        nlp = _get_nlp()
    except Exception:
        nlp = None
    for index, sentence in enumerate(_sentence_candidates(text)):
        if len(sentence.split()) < 6 or sentence.endswith("?"):
            continue
        score = 0
        if re.search(r"\d", sentence):
            score += 2
        if assertive.search(sentence):
            score += 2
        if nlp is not None and nlp(sentence).ents:
            score += 2
        if score:
            scored.append((score, -index, sentence))
    scored.sort(reverse=True)
    return [sentence for _, _, sentence in scored[:max_claims]]


def _special_tokens(claim: str) -> list[str]:
    """Extract intact alphanumeric/hyphenated tokens from the original claim."""
    pattern = r"\b[A-Za-z]*\d+[A-Za-z0-9-]*\b|\b[A-Z]{2,}[A-Z0-9-]*\b"
    tokens: list[str] = []
    for token in re.findall(pattern, claim):
        if token.casefold() in QUERY_NOISE_WORDS:
            continue
        if token.lower() not in {item.lower() for item in tokens}:
            tokens.append(token)
    return tokens


def _content_candidates(claim: str, special: list[str]) -> list[str]:
    special_fragments = {
        fragment.lower() for token in special for fragment in re.findall(r"[A-Za-z0-9]+", token)
    }
    try:
        tokens = _get_nlp()(claim)
        words = [
            token.text
            for token in tokens
            if (token.pos_ in {"NOUN", "PROPN", "NUM"} or token.like_num)
            and not token.is_stop
            and token.text.casefold() not in QUERY_NOISE_WORDS
            and len(token.text) > 1
            and token.text.lower() not in special_fragments
            and re.search(r"[\w\d]", token.text)
        ]
    except Exception:
        stopwords = {
            "a",
            "an",
            "and",
            "are",
            "the",
            "is",
            "of",
            "to",
            "in",
            "on",
            "for",
            "that",
            "this",
            "with",
        }
        words = [
            word
            for word in re.findall(r"[A-Za-z0-9-]+", claim)
            if word.lower() not in stopwords
            and word.lower() not in QUERY_NOISE_WORDS
            and word.lower() not in special_fragments
        ]
    unique: list[str] = []
    for word in words:
        if word.lower() not in {item.lower() for item in unique}:
            unique.append(word)
    return unique


def _natural_query_phrase(claim: str) -> str:
    """Keep a short, readable phrase in the source order after headline noise."""
    source_words = re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", claim)
    words: list[str] = []
    index = 0
    while index < len(source_words):
        current = source_words[index]
        if current.casefold() == "just" and index + 1 < len(source_words):
            if source_words[index + 1].casefold() == "in":
                index += 2
                continue
        if current.casefold() not in QUERY_NOISE_WORDS:
            words.append(current)
        index += 1
    return " ".join(words[:8]) if len(words) >= 6 else ""


def build_queries(claim: str) -> list[str]:
    """Build natural and keyword queries from specific to broad."""
    special = _special_tokens(claim)
    content = _content_candidates(claim, special)
    preferred: list[str] = []
    seen: set[str] = set()
    for word in special + content:
        if word.lower() not in seen:
            preferred.append(word)
            seen.add(word.lower())
    queries: list[str] = []
    phrase = _natural_query_phrase(claim)
    if phrase:
        queries.append(phrase)
    for count in (3, 2):
        query = " ".join(preferred[:count]).strip()
        if query and query not in queries:
            queries.append(query)
    if len(claim) <= 100 and claim not in queries:
        queries.append(claim)
    return queries


def condense_claim(claim: str, max_words: int = 6) -> str:
    """Compatibility helper returning the most-specific query."""
    queries = build_queries(claim)
    return queries[0][:] if queries else ""


def _wait_for_rate_limit() -> None:
    global _last_request_at
    with _rate_lock:
        wait = MIN_REQUEST_INTERVAL - (time.monotonic() - _last_request_at)
        if wait > 0:
            time.sleep(wait)
        _last_request_at = time.monotonic()


def _empty(reason: str, queries_tried: list[str] | None = None) -> dict[str, Any]:
    return {
        "results": [],
        "reason": reason,
        "match_note": NO_RELEVANT_NOTE if reason == "no_relevant_matches" else MATCH_NOTE,
        "query_used": None,
        "queries_tried": queries_tried or [],
    }


def _redact(value: object, key: str | None = None) -> str:
    text = str(value)
    if key:
        text = text.replace(key, "[REDACTED]")
    return text.replace("key=", "key=[REDACTED]")


def _word_set(value: str) -> set[str]:
    return {word.lower() for word in re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", value)}


def _entity_tokens(value: str) -> tuple[set[str], bool]:
    try:
        doc = _get_nlp()(value)
    except Exception:
        return set(), False
    entity_tokens: set[str] = set()
    for entity in doc.ents:
        if entity.label_ not in ENTITY_LABELS:
            continue
        entity_tokens.update(token.text.lower() for token in entity)
        if entity.label_ == "PERSON" and entity.start > 0:
            previous = doc[entity.start - 1].text.lower()
            if previous in ROLE_WORDS:
                entity_tokens.add(previous)
    return entity_tokens, True


def _meaningful_tokens(value: str, entity_aware: bool = True) -> tuple[set[str], bool]:
    tokens = _word_set(value)
    # Treat common spellings of the COVID-19 entity as equivalent while still
    # preserving ordinary alphanumeric and hyphenated tokens such as 5G.
    if "cov" in tokens and "19" in tokens:
        tokens.add("covid-19")
        tokens.add("coronavirus")
    if "covid-19" in tokens or "covid" in tokens:
        tokens.add("coronavirus")
    entity_tokens, available = _entity_tokens(value) if entity_aware else (set(), False)
    keep_aliases = COVID_ALIASES | {"cov", "19"}
    meaningful = {
        token
        for token in tokens
        if token not in STOP_WORDS
        and (token not in entity_tokens or bool(re.search(r"\d", token)) or token in keep_aliases)
    }
    return meaningful, available


def _rank_reviews(items: object, query: str) -> list[dict[str, Any]]:
    if not isinstance(items, list):
        raise ValueError("claims must be a list")
    query_words = _word_set(query)
    all_ranked: list[tuple[int, int, dict[str, Any]]] = []
    ordinal = 0
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("claim item must be an object")
        matched_claim = str(item.get("text", "")).strip()
        if not matched_claim:
            continue
        overlap = len(query_words & _word_set(matched_claim))
        reviews = item.get("claimReview", [])
        if not isinstance(reviews, list):
            raise ValueError("claimReview must be a list")
        for review in reviews:
            if not isinstance(review, dict):
                continue
            publisher = review.get("publisher", {})
            if not isinstance(publisher, dict):
                publisher = {}
            all_ranked.append(
                (
                    overlap,
                    -ordinal,
                    {
                        "claim_text": matched_claim,
                        "publisher": publisher.get("name"),
                        "textual_rating": str(review.get("textualRating", ""))[:200],
                        "review_url": review.get("url"),
                        "review_date": review.get("reviewDate"),
                    },
                )
            )
            ordinal += 1
    all_ranked.sort(key=lambda row: (row[0], row[1]), reverse=True)
    return [row[2] for row in all_ranked[:5]]


def _filter_relevant(results: list[dict[str, Any]], claim: str) -> list[dict[str, Any]]:
    claim_tokens, claim_nlp_available = _meaningful_tokens(claim)
    claim_order = [token for token in re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", claim.lower())]
    if "cov" in claim_order and "19" in claim_order:
        claim_order.append("coronavirus")
    if "covid-19" in claim_order or "covid" in claim_order:
        claim_order.append("coronavirus")
    relevant: list[dict[str, Any]] = []
    all_nlp_available = claim_nlp_available
    for result in results:
        result_tokens, result_nlp_available = _meaningful_tokens(result.get("claim_text", ""))
        all_nlp_available = all_nlp_available and result_nlp_available
        overlap_terms = claim_tokens & result_tokens
        overlap = len(overlap_terms)
        if overlap < 2:
            continue
        result = dict(result)
        result["matched_terms"] = list(dict.fromkeys(term for term in claim_order if term in overlap_terms))
        result["relevance"] = "strong" if overlap >= 3 and all_nlp_available else "weak"
        relevant.append(result)
    if not all_nlp_available:
        for result in relevant:
            result["relevance"] = "weak"
    return relevant[:5]


@lru_cache(maxsize=256)
def _search_query_cached(
    query: str, key: str, language_code: str = "en", timeout_seconds: float = TIMEOUT_SECONDS
) -> dict[str, Any]:
    params = {"key": key, "query": query, "languageCode": language_code}
    last_reason = "timeout"
    for _ in range(2):
        try:
            _wait_for_rate_limit()
            response = requests.get(
                API_URL, params=params, timeout=min(TIMEOUT_SECONDS, timeout_seconds)
            )
            status = getattr(response, "status_code", 200)
            if status != 200:
                return _empty(f"http_{status}")
            try:
                payload = response.json()
                ranked = _rank_reviews(payload.get("claims", []), query)
            except (ValueError, TypeError, AttributeError) as exc:
                logger.info("Fact-check parse error: {}", _redact(exc, key))
                return _empty("parse_error")
            return (
                {"results": ranked, "match_note": MATCH_NOTE, "raw_hits": len(payload.get("claims", []))}
                if ranked
                else {**_empty("no_matches"), "raw_hits": len(payload.get("claims", []))}
            )
        except requests.Timeout as exc:
            last_reason = "timeout"
            logger.info("Fact-check timeout: {}", _redact(exc, key))
        except requests.RequestException as exc:
            last_reason = "error"
            logger.info("Fact-check request error: {}", _redact(exc, key))
    return _empty(last_reason)


def search_factchecks(claim: str, language_code: str = "en") -> dict[str, Any]:
    key = os.environ.get("FACTCHECK_API_KEY")
    queries = build_queries(claim)
    if not key:
        return _empty("no_api_key", queries)
    tried: list[str] = []
    saw_results = False
    for query in queries:
        tried.append(query)
        outcome = _search_query_cached(query, key, language_code)
        raw_results = outcome.get("results", [])
        raw_hits = int(outcome.get("raw_hits", len(raw_results)))
        relevant: list[dict[str, Any]] = []
        if raw_results:
            relevant = _filter_relevant(raw_results, claim)
        logger.info(
            "Fact-check query={!r} raw_hits={} relevant_hits={}",
            _redact(query, key),
            raw_hits,
            len(relevant),
        )
        if raw_results:
            saw_results = True
            relevant_titles = {str(item.get("claim_text", "")) for item in relevant}
            for item in raw_results:
                title = str(item.get("claim_text", ""))
                if title and title not in relevant_titles:
                    logger.info("Rejected fact-check title={!r}", _redact(title, key))
            if relevant:
                outcome["results"] = relevant
                outcome["query_used"] = query
                outcome["queries_tried"] = tried
                return outcome
            continue
        if outcome.get("reason") == "no_matches":
            continue
        if outcome.get("reason") == "no_relevant_matches":
            saw_results = True
            continue
        if outcome.get("reason") != "no_matches":
            outcome["queries_tried"] = tried
            return outcome
    return _empty("no_relevant_matches" if saw_results else "no_matches", tried)


def fact_checks_for_request(text: str, max_claims: int = 3) -> dict[str, Any]:
    started = time.monotonic()
    try:
        if not os.environ.get("FACTCHECK_API_KEY"):
            return _empty("no_api_key")
        claims = extract_claims(text, max_claims=max_claims)
        if not claims:
            return _empty("no_claims")
        executor = ThreadPoolExecutor(max_workers=len(claims), thread_name_prefix="factcheck")
        futures = [executor.submit(search_factchecks, claim) for claim in claims]
        results: list[dict[str, Any]] = []
        tried: list[str] = []
        query_used = None
        try:
            remaining = max(0.0, REQUEST_BUDGET_SECONDS - (time.monotonic() - started))
            for future in as_completed(futures, timeout=remaining):
                outcome = future.result()
                tried.extend(
                    query for query in outcome.get("queries_tried", []) if query not in tried
                )
                results.extend(outcome.get("results", []))
                query_used = query_used or outcome.get("query_used")
                if outcome.get("reason") and not results:
                    return _empty(outcome["reason"], tried)
        finally:
            executor.shutdown(wait=False, cancel_futures=True)
        if time.monotonic() - started > 6.0:
            return _empty("timeout", tried)
        if results:
            return {
                "results": results[:5],
                "match_note": MATCH_NOTE,
                "query_used": query_used,
                "queries_tried": tried,
            }
        return _empty("no_matches", tried)
    except TimeoutError:
        return _empty("timeout")
    except Exception as exc:
        logger.info("Fact-check error: {}", _redact(exc, os.environ.get("FACTCHECK_API_KEY")))
        return _empty("error")


def fact_checks_for_text(text: str, max_claims: int = 3) -> list[dict[str, Any]]:
    """Legacy deep-endpoint adapter; returns only matched records."""
    return fact_checks_for_request(text, max_claims=max_claims).get("results", [])
