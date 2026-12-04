import os
import secrets
import time
from collections import deque
from statistics import median
from typing import Any, TypedDict

from fastapi import APIRouter, HTTPException, Request, Response
from loguru import logger
from pydantic import BaseModel, Field, RootModel, field_validator
from slowapi import Limiter
from slowapi.util import get_remote_address

from distilbert_predictor import distilbert_predictor
from factcheck import fact_checks_for_request, fact_checks_for_text
from predictor import predictor

router = APIRouter()
limiter = Limiter(key_func=get_remote_address)

START_TIME = time.time()
MIN_WORDS_FOR_STYLE_SCORE = 100


def style_min_words() -> int:
    """Read the conservative, non-tuned short-text threshold from the environment."""
    try:
        return max(0, int(os.environ.get("STYLE_MIN_WORDS", str(MIN_WORDS_FOR_STYLE_SCORE))))
    except ValueError:
        return MIN_WORDS_FOR_STYLE_SCORE

class MetricsState(TypedDict):
    total: int
    fake: int
    real: int
    abstained: int
    confidence_sum: float
    fact_check_requests: int
    fact_check_cards: int
    fact_check_reasons: dict[str, int]
    latencies_ms: deque[float]


# ── Metrics counters ──────────────────────────────────────────────────────────
_metrics: MetricsState = {
    "total": 0,
    "fake": 0,
    "real": 0,
    "abstained": 0,
    "confidence_sum": 0.0,
    "fact_check_requests": 0,
    "fact_check_cards": 0,
    "fact_check_reasons": {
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
    },
    "latencies_ms": deque(maxlen=200),
}
METRICS_ACCESS_TOKEN = os.environ.get("METRICS_ACCESS_TOKEN")


def _record_fact_check(result: dict[str, Any]) -> None:
    _metrics["fact_check_requests"] += 1
    cards = len(result.get("results", []))
    _metrics["fact_check_cards"] += cards
    reason = result.get("reason")
    if cards:
        bucket = "results"
    else:
        bucket = "http_*" if str(reason).startswith("http_") else str(reason or "other")
    if bucket not in _metrics["fact_check_reasons"]:
        bucket = "other"
    _metrics["fact_check_reasons"][bucket] += 1


def _latency_summary() -> tuple[float | None, float | None]:
    values = sorted(_metrics["latencies_ms"])
    if not values:
        return None, None
    p95_index = max(0, min(len(values) - 1, int((len(values) * 0.95) + 0.999999) - 1))
    return round(float(median(values)), 1), round(float(values[p95_index]), 1)


# ── Schemas ───────────────────────────────────────────────────────────────────
class AnalyzeRequest(BaseModel):
    text: str = Field(..., max_length=10000, description="Article body text")
    title: str = Field("", max_length=500, description="Optional article headline")
    include_fact_checks: bool = Field(
        False, description="Look up existing fact checks for extracted claims"
    )

    @field_validator("text", "title", mode="before")
    @classmethod
    def strip_whitespace(cls, v: str) -> str:
        if isinstance(v, str):
            return v.strip()
        return v

    @field_validator("text")
    @classmethod
    def check_length(cls, v: str) -> str:
        if len(v) < 20:
            raise ValueError("Article text must be at least 20 characters")
        return v


class HealthResponse(BaseModel):
    status: str
    models_loaded: bool
    uptime_seconds: float
    api_version: str = "2.0.0"


class MetricsResponse(BaseModel):
    total_requests: int
    fake_detected: int
    real_detected: int
    abstained: int
    avg_confidence: float
    uptime_seconds: float
    models_loaded: bool
    api_version: str
    fact_check_requests: int
    fact_check_cards: int
    fact_check_reasons: dict[str, int] = Field(
        ...,
        description=(
            "Counts by outcome: results means cards returned; other means an "
            "unrecognized reason code."
        ),
    )
    latency_median_ms: float | None = None
    latency_p95_ms: float | None = None
    metrics_note: str = "Counters reset when the server restarts."


class ErrorResponse(BaseModel):
    detail: str | None = None
    error: str | None = None
    message: str | None = None
    request_id: str | None = None


class ModelPrediction(BaseModel):
    name: str
    label: str
    is_fake: bool
    confidence: float


class AnalyzeResponse(BaseModel):
    ensemble_is_fake: bool
    ensemble_label: str
    overall_confidence: float
    fake_votes: int
    real_votes: int
    total_models: int
    models: dict[str, ModelPrediction]
    processed_length: int
    processing_time_ms: float
    fact_checks: dict[str, Any] | list[Any] = Field(default_factory=list)
    style_explanation: dict[str, Any] | None = None
    style_score_reliable: bool
    style_score_note: str
    style_min_words: int
    word_count: int


class DeepAnalyzeResponse(BaseModel):
    label: str
    confidence: float
    processing_time_ms: float
    fact_checks: list[dict[str, Any]] = Field(default_factory=list)


class ModelInfo(BaseModel):
    name: str
    accuracy: float
    brier_score: float | None = None
    calibration_method: str | None = None


class ModelsInfoResponse(RootModel[dict[str, ModelInfo]]):
    """Named root model so the existing dynamic model-key JSON is preserved."""


ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    429: {"model": ErrorResponse},
    500: {"model": ErrorResponse},
    503: {"model": ErrorResponse},
}


# ── Routes ────────────────────────────────────────────────────────────────────
@router.get(
    "/health",
    response_model=HealthResponse,
    responses={
        503: {"description": "Application is available but trusted model artifacts are not ready."}
    },
    tags=["System"],
)
async def health(response: Response):
    ready = bool(predictor.loaded)
    response.status_code = 200 if ready else 503
    return {
        "status": "ok" if ready else "not_ready",
        "models_loaded": ready,
        "uptime_seconds": round(time.time() - START_TIME, 1),
        "api_version": "2.0.0",
    }


@router.get(
    "/models/info",
    response_model=ModelsInfoResponse,
    responses=ERROR_RESPONSES,
    tags=["System"],
)
async def models_info():
    """Return accuracy statistics for all trained models."""
    if not predictor.loaded:
        raise HTTPException(
            503,
            "Model information unavailable: trusted model artifacts are not ready.",
        )
    return predictor.get_model_info()


@router.get("/metrics", response_model=MetricsResponse, tags=["System"])
async def metrics_endpoint(request: Request):
    """Return metrics only when deployment config supplies a bearer token."""
    if not METRICS_ACCESS_TOKEN:
        raise HTTPException(status_code=404, detail="Not found")

    scheme, _, supplied_token = request.headers.get("Authorization", "").partition(" ")
    if (
        scheme.lower() != "bearer"
        or not supplied_token
        or not secrets.compare_digest(supplied_token, METRICS_ACCESS_TOKEN)
    ):
        raise HTTPException(
            status_code=401,
            detail="Metrics authorization required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    total = _metrics["total"]
    classified = _metrics["fake"] + _metrics["real"]
    avg_conf = round(_metrics["confidence_sum"] / classified, 2) if classified > 0 else 0.0
    latency_median_ms, latency_p95_ms = _latency_summary()
    return {
        "total_requests": total,
        "fake_detected": _metrics["fake"],
        "real_detected": _metrics["real"],
        "abstained": _metrics["abstained"],
        "avg_confidence": avg_conf,
        "uptime_seconds": round(time.time() - START_TIME, 1),
        "models_loaded": predictor.loaded,
        "api_version": "2.0.0",
        "fact_check_requests": _metrics["fact_check_requests"],
        "fact_check_cards": _metrics["fact_check_cards"],
        "fact_check_reasons": dict(_metrics["fact_check_reasons"]),
        "latency_median_ms": latency_median_ms,
        "latency_p95_ms": latency_p95_ms,
        "metrics_note": "Counters reset when the server restarts.",
    }


@router.post(
    "/analyze",
    response_model=AnalyzeResponse,
    response_model_exclude_none=True,
    responses={
        **ERROR_RESPONSES,
        503: {
            "model": ErrorResponse,
            "description": "Inference is unavailable until trusted model artifacts are ready.",
        },
    },
    tags=["Detection"],
)
@limiter.limit("10/minute")
async def analyze(request: Request, req: AnalyzeRequest):
    """
    Analyze a news article and return ensemble fake/real prediction
    with confidence scores from each of the 5 production ML models.
    """
    if not predictor.loaded:
        raise HTTPException(
            503,
            "Inference unavailable: trusted model artifacts are not ready.",
        )

    start = time.time()
    try:
        result = predictor.predict(title=req.title, text=req.text)
    except Exception as e:
        logger.error(f"Prediction failed: {e}")
        raise HTTPException(500, "Analysis failed, please try again")

    result["processing_time_ms"] = round((time.time() - start) * 1000, 1)

    combined_text = " ".join((req.title, req.text)).strip()
    word_count = len(combined_text.split())
    reliable = word_count >= style_min_words()
    result["style_score_reliable"] = reliable
    result["style_score_note"] = (
        "Style score is based on enough text for the conservative threshold."
        if reliable
        else "Too short for a reliable style score"
    )
    result["style_min_words"] = style_min_words()
    result["word_count"] = word_count
    if reliable:
        try:
            result["style_explanation"] = predictor.explain_style(title=req.title, text=req.text)
        except Exception as e:
            logger.warning(f"Style explanation unavailable: {e}")

    _metrics["total"] += 1
    if reliable:
        _metrics["fake" if result["ensemble_is_fake"] else "real"] += 1
        _metrics["confidence_sum"] += result["overall_confidence"]
    else:
        _metrics["abstained"] += 1

    logger.info(
        f"Analyzed {len(req.text)}ch -> {result['ensemble_label']} "
        f"({result['overall_confidence']}%) in {result['processing_time_ms']}ms"
    )
    if req.include_fact_checks:
        try:
            fact_check_result = fact_checks_for_request(f"{req.title}. {req.text}")
        except Exception:
            fact_check_result = {"results": [], "reason": "error"}
        _record_fact_check(fact_check_result)
        result["fact_checks"] = fact_check_result
    _metrics["latencies_ms"].append((time.time() - start) * 1000)
    return result


@router.post(
    "/analyze/deep",
    response_model=DeepAnalyzeResponse,
    responses=ERROR_RESPONSES,
    tags=["Detection"],
)
@limiter.limit("5/minute")
async def analyze_deep(request: Request, req: AnalyzeRequest):
    """
    Analyze a news article using ONLY the DistilBERT model.
    """
    if not distilbert_predictor.loaded:
        raise HTTPException(
            503, "DistilBERT model unavailable on this deployment. Use /analyze instead."
        )

    start = time.time()
    try:
        result = distilbert_predictor.predict_distilbert(title=req.title, text=req.text)
    except Exception as e:
        logger.error(f"DistilBERT prediction failed: {e}")
        raise HTTPException(500, "Analysis failed, please try again")

    processing_time_ms = round((time.time() - start) * 1000, 1)

    logger.info(
        f"Deep Analyzed {len(req.text)}ch -> {result['label']} "
        f"({result['confidence']}%) in {processing_time_ms}ms"
    )

    return {
        "label": result["label"],
        "confidence": result["confidence"],
        "processing_time_ms": processing_time_ms,
        "fact_checks": fact_checks_for_text(f"{req.title}. {req.text}"),
    }
