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

API_URL = "https://factchecktools.googleapis.com/v1alpha1/claims:search"
TIMEOUT_SECONDS = 5
MIN_REQUEST_INTERVAL = 0.05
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


def _wait_for_rate_limit() -> None:
    global _last_request_at
    with _rate_lock:
        wait = MIN_REQUEST_INTERVAL - (time.monotonic() - _last_request_at)
        if wait > 0:
            time.sleep(wait)
        _last_request_at = time.monotonic()


def _empty(reason: str) -> dict[str, Any]:
    return {"results": [], "reason": reason}


@lru_cache(maxsize=128)
def _search_factchecks_cached(
    claim: str, key: str, timeout_seconds: float = TIMEOUT_SECONDS
) -> dict[str, Any]:
    """Search existing fact checks; never infer a verdict when the API is silent."""
    params = {"key": key, "query": claim}
    last_reason = "request_failed"
    for _ in range(2):
        try:
            _wait_for_rate_limit()
            response = requests.get(
                API_URL, params=params, timeout=min(TIMEOUT_SECONDS, timeout_seconds)
            )
            response.raise_for_status()
            payload = response.json()
            results = []
            for item in payload.get("claims", []):
                for review in item.get("claimReview", []):
                    results.append(
                        {
                            "claim_text": claim,
                            "publisher": review.get("publisher", {}).get("name"),
                            "rating": review.get("textualRating"),
                            "review_url": review.get("url"),
                            "review_date": review.get("reviewDate"),
                        }
                    )
            return {"results": results}
        except requests.Timeout:
            last_reason = "timeout"
        except (requests.RequestException, ValueError, TypeError, AttributeError):
            last_reason = "malformed_or_failed_response"
    return _empty(last_reason)


def search_factchecks(claim: str) -> dict[str, Any]:
    key = os.environ.get("FACTCHECK_API_KEY")
    if not key:
        return _empty("no_api_key")
    return _search_factchecks_cached(claim, key)


def fact_checks_for_request(text: str, max_claims: int = 3) -> dict[str, Any]:
    """Run extraction and lookups under a strict six-second request budget."""
    started = time.monotonic()
    try:
        if not os.environ.get("FACTCHECK_API_KEY"):
            return _empty("no_api_key")
        claims = extract_claims(text, max_claims=max_claims)
        if not claims:
            return _empty("no_claims")
        if time.monotonic() - started >= 5.8:
            return _empty("timeout")
        results: list[dict[str, Any]] = []
        executor = ThreadPoolExecutor(max_workers=len(claims), thread_name_prefix="factcheck")
        futures = [executor.submit(search_factchecks, claim) for claim in claims]
        try:
            remaining = max(0.0, 5.8 - (time.monotonic() - started))
            for future in as_completed(futures, timeout=remaining):
                outcome = future.result()
                if outcome.get("reason") in {"timeout", "error", "malformed_or_failed_response"}:
                    return _empty("timeout" if outcome["reason"] == "timeout" else "error")
                results.extend(outcome.get("results", []))
        finally:
            executor.shutdown(wait=False, cancel_futures=True)
        if time.monotonic() - started > 6.0:
            return _empty("timeout")
        return {"results": results}
    except TimeoutError:
        return _empty("timeout")
    except Exception:
        return _empty("error")


def fact_checks_for_text(text: str, max_claims: int = 3) -> list[dict[str, Any]]:
    """Collect only API-backed review records for the text's extracted claims."""
    results: list[dict[str, Any]] = []
    for claim in extract_claims(text, max_claims=max_claims):
        results.extend(search_factchecks(claim).get("results", []))
    return results
