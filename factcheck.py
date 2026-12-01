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


def condense_claim(claim: str, max_words: int = 6) -> str:
    """Keep 3–6 topical nouns, proper nouns, or numbers for API matching."""
    try:
        tokens = _get_nlp()(claim)
        words = [
            token.text
            for token in tokens
            if (token.pos_ in {"NOUN", "PROPN", "NUM"} or token.like_num)
            and not token.is_stop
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
            word for word in re.findall(r"[A-Za-z0-9]+", claim) if word.lower() not in stopwords
        ]
    unique: list[str] = []
    for word in words:
        if word.lower() not in {item.lower() for item in unique}:
            unique.append(word)
    if len(unique) < 3:
        fallback = [
            word
            for word in re.findall(r"[A-Za-z0-9]+", claim)
            if word.lower() not in {"the", "is", "a", "of", "to"}
        ]
        for word in fallback:
            if word.lower() not in {item.lower() for item in unique}:
                unique.append(word)
            if len(unique) >= 3:
                break
    return " ".join(unique[:max_words])


def _wait_for_rate_limit() -> None:
    global _last_request_at
    with _rate_lock:
        wait = MIN_REQUEST_INTERVAL - (time.monotonic() - _last_request_at)
        if wait > 0:
            time.sleep(wait)
        _last_request_at = time.monotonic()


def _empty(reason: str) -> dict[str, Any]:
    return {"results": [], "reason": reason, "match_note": MATCH_NOTE}


def _redact(value: object, key: str | None = None) -> str:
    text = str(value)
    if key:
        text = text.replace(key, "[REDACTED]")
    return text.replace("key=", "key=[REDACTED]")


def _word_set(value: str) -> set[str]:
    return {word.lower() for word in re.findall(r"[A-Za-z0-9]+", value)}


def _rank_reviews(items: object, query: str) -> list[dict[str, Any]]:
    if not isinstance(items, list):
        raise ValueError("claims must be a list")
    query_words = _word_set(query)
    ranked: list[tuple[int, int, dict[str, Any]]] = []
    ordinal = 0
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("claim item must be an object")
        matched_claim = str(item.get("text", "")).strip()
        if not matched_claim:
            continue
        overlap = len(query_words & _word_set(matched_claim))
        if overlap == 0:
            continue
        reviews = item.get("claimReview", [])
        if not isinstance(reviews, list):
            raise ValueError("claimReview must be a list")
        for review in reviews:
            if not isinstance(review, dict):
                continue
            publisher = review.get("publisher", {})
            if not isinstance(publisher, dict):
                publisher = {}
            ranked.append(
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
    ranked.sort(key=lambda row: (row[0], row[1]), reverse=True)
    return [row[2] for row in ranked[:5]]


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
            logger.info("Fact-check query={!r} HTTP status={} hits={}", _redact(query, key), status, 0)
            if status != 200:
                return _empty(f"http_{status}")
            try:
                payload = response.json()
            except (ValueError, TypeError) as exc:
                logger.info("Fact-check response parse error: {}", _redact(exc, key))
                return _empty("parse_error")
            ranked = _rank_reviews(payload.get("claims", []), query)
            logger.info("Fact-check query={!r} HTTP status={} hits={}", _redact(query, key), status, len(ranked))
            return {"results": ranked, "match_note": MATCH_NOTE} if ranked else _empty("no_matches")
        except requests.Timeout as exc:
            last_reason = "timeout"
            logger.info("Fact-check timeout: {}", _redact(exc, key))
        except requests.RequestException as exc:
            last_reason = "error"
            logger.info("Fact-check request error: {}", _redact(exc, key))
        except (ValueError, TypeError, AttributeError) as exc:
            last_reason = "parse_error"
            logger.info("Fact-check parse error: {}", _redact(exc, key))
    return _empty(last_reason)


def search_factchecks(claim: str, language_code: str = "en") -> dict[str, Any]:
    """Search condensed keywords first, then the full claim once if needed."""
    key = os.environ.get("FACTCHECK_API_KEY")
    if not key:
        return _empty("no_api_key")
    condensed = condense_claim(claim)
    first = _search_query_cached(condensed, key, language_code)
    if first.get("results"):
        return first
    if first.get("reason") != "no_matches":
        return first
    return _search_query_cached(claim, key, language_code)


def fact_checks_for_request(text: str, max_claims: int = 3) -> dict[str, Any]:
    """Run extraction and lookups under a strict six-second request budget."""
    started = time.monotonic()
    try:
        if not os.environ.get("FACTCHECK_API_KEY"):
            return _empty("no_api_key")
        claims = extract_claims(text, max_claims=max_claims)
        if not claims:
            return _empty("no_claims")
        if time.monotonic() - started >= REQUEST_BUDGET_SECONDS:
            return _empty("timeout")
        executor = ThreadPoolExecutor(max_workers=len(claims), thread_name_prefix="factcheck")
        futures = [executor.submit(search_factchecks, claim) for claim in claims]
        results: list[dict[str, Any]] = []
        try:
            remaining = max(0.0, REQUEST_BUDGET_SECONDS - (time.monotonic() - started))
            for future in as_completed(futures, timeout=remaining):
                outcome = future.result()
                if outcome.get("reason"):
                    return _empty(outcome["reason"])
                results.extend(outcome.get("results", []))
        finally:
            executor.shutdown(wait=False, cancel_futures=True)
        if time.monotonic() - started > 6.0:
            return _empty("timeout")
        return {"results": results, "match_note": MATCH_NOTE} if results else _empty("no_matches")
    except TimeoutError:
        return _empty("timeout")
    except Exception as exc:
        logger.info("Fact-check error: {}", _redact(exc, os.environ.get("FACTCHECK_API_KEY")))
        return _empty("error")


def fact_checks_for_text(text: str, max_claims: int = 3) -> list[dict[str, Any]]:
    """Legacy deep-endpoint adapter; returns only matched records."""
    return fact_checks_for_request(text, max_claims=max_claims).get("results", [])
