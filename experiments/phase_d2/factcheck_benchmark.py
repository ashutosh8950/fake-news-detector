"""Benchmark the production fact-check matcher without redistributing row text."""

from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
import sys
import time
from pathlib import Path
from typing import Any, Callable, Iterable

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Root path insertion above is required for direct script execution.
from factcheck import _cache_clear, search_factchecks  # noqa: E402

Z_95 = 1.959963984540054
TRANSPORT_PREFIXES = ("timeout", "http_", "error", "parse_error")
NON_RATE_PREFIXES = TRANSPORT_PREFIXES + ("no_api_key",)
ABSTAIN_REASONS = {"no_matches", "no_relevant_matches"}
REQUIRED_COLUMNS = {"id", "text", "label"}


def wilson_interval(successes: int, total: int) -> list[float] | None:
    if total == 0:
        return None
    z2 = Z_95**2
    proportion = successes / total
    denominator = 1 + z2 / total
    centre = (proportion + z2 / (2 * total)) / denominator
    margin = Z_95 * ((proportion * (1 - proportion) / total + z2 / (4 * total**2)) ** 0.5) / denominator
    return [max(0.0, centre - margin), min(1.0, centre + margin)]


def is_transport_failure(reason: str) -> bool:
    return reason.startswith(TRANSPORT_PREFIXES)


def is_excluded_from_rates(reason: str) -> bool:
    return reason.startswith(NON_RATE_PREFIXES)


def load_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    missing = REQUIRED_COLUMNS - set(rows[0]) if rows else REQUIRED_COLUMNS
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")
    return rows


def subgroup_for_row(row: dict[str, str]) -> str:
    if row["label"] == "false_claim":
        return "false_claim"
    notes = row.get("notes", "").strip().casefold()
    if notes == "rated true":
        return "real_rated_true"
    if notes.startswith("news excerpt"):
        return "real_news"
    return "real_other"


def evaluate_rows(
    rows: Iterable[dict[str, str]],
    search: Callable[[str], dict[str, Any]] = search_factchecks,
    sleep_seconds: float = 0.3,
) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    for row in rows:
        _cache_clear()
        started = time.monotonic()
        result = search(row["text"])
        elapsed_ms = round((time.monotonic() - started) * 1000, 1)
        cards = result.get("results", [])
        top_relevance = cards[0].get("relevance") if cards else None
        output.append(
            {
                "id": row["id"],
                "label": row["label"],
                "subgroup": subgroup_for_row(row),
                "reason": "results" if cards else result.get("reason", "NOT FOUND"),
                "relevant_cards": len(cards),
                "top_relevance": top_relevance,
                "queries_tried": len(result.get("queries_tried", [])),
                "elapsed_ms": elapsed_ms,
            }
        )
        if sleep_seconds:
            time.sleep(sleep_seconds)
    return output


def _rate(rows: list[dict[str, Any]], label: str, success: Callable[[dict[str, Any]], bool]) -> dict[str, Any]:
    return _rate_subset(rows, lambda row: row["label"] == label, success)


def _rate_subset(
    rows: list[dict[str, Any]],
    belongs: Callable[[dict[str, Any]], bool],
    success: Callable[[dict[str, Any]], bool],
) -> dict[str, Any]:
    subset = [row for row in rows if belongs(row)]
    eligible = [row for row in subset if not is_excluded_from_rates(str(row["reason"]))]
    successes = sum(success(row) for row in eligible)
    return {
        "successes": successes,
        "eligible": len(eligible),
        "rate": successes / len(eligible) if eligible else None,
        "wilson_95_ci": wilson_interval(successes, len(eligible)),
        "transport_failures_excluded": len(subset) - len(eligible),
    }


def _top_relevance_rate(
    rows: list[dict[str, Any]], subgroup: str, relevance: str
) -> dict[str, Any]:
    return _rate_subset(
        rows,
        lambda row: row.get("subgroup") == subgroup and row["relevant_cards"] > 0,
        lambda row: row.get("top_relevance") == relevance,
    )


def subgroup_metrics(rows: list[dict[str, Any]], subgroup: str) -> dict[str, Any]:
    card_rate = _rate_subset(
        rows,
        lambda row: row.get("subgroup") == subgroup,
        lambda row: row["relevant_cards"] > 0,
    )
    return {
        "card_rate": card_rate,
        "top_card_relevance": {
            "strong": _top_relevance_rate(rows, subgroup, "strong"),
            "weak": _top_relevance_rate(rows, subgroup, "weak"),
        },
    }


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if rows and all(row["reason"] == "no_api_key" for row in rows):
        return {
            "status": "NOT RUN",
            "reason": "no_api_key",
            "rows": len(rows),
            "interpretation": "No API key was available; no benchmark rates were computed.",
        }
    latencies = [float(row["elapsed_ms"]) for row in rows]
    transport = [row for row in rows if is_transport_failure(str(row["reason"]))]
    return {
        "status": "OK",
        "rows": len(rows),
        "coverage_false_claim": _rate(rows, "false_claim", lambda row: row["relevant_cards"] > 0),
        "false_match_rate_real": _rate(rows, "real", lambda row: row["relevant_cards"] > 0),
        "abstain_rate": {
            label: _rate(rows, label, lambda row: row["reason"] in ABSTAIN_REASONS)
            for label in ("false_claim", "real")
        },
        "subgroup_rates": {
            subgroup: subgroup_metrics(rows, subgroup)
            for subgroup in ("false_claim", "real_news", "real_rated_true")
        },
        "transport_failures": {
            "count": len(transport),
            "by_reason": {
                reason: sum(row["reason"] == reason for row in transport)
                for reason in sorted({row["reason"] for row in transport})
            },
        },
        "latency_ms": {
            "median": statistics.median(latencies) if latencies else None,
            "p95": (
                sorted(latencies)[min(len(latencies) - 1, int(len(latencies) * 0.95))]
                if latencies
                else None
            ),
        },
        "interpretation": (
            "These are matcher coverage and false-match rates on a small pilot set, not accuracy. "
            "False-claim rows came from the same Google API, so coverage is circular and optimistic; "
            "real rows are few; results depend on the Google index at run time."
        ),
    }


def write_local_rows(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "id",
        "label",
        "subgroup",
        "reason",
        "relevant_cards",
        "top_relevance",
        "queries_tried",
        "elapsed_ms",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("experiments/phase_c/indian_set/indian_set.csv"),
    )
    parser.add_argument(
        "--local-output", type=Path, default=Path("experiments/phase_d2/local_rows.csv")
    )
    parser.add_argument(
        "--results", type=Path, default=Path("experiments/phase_d2/results/factcheck_benchmark.json")
    )
    args = parser.parse_args()
    if not os.environ.get("FACTCHECK_API_KEY"):
        print("FACTCHECK_API_KEY is not set; benchmark will record no_api_key without making network calls.")
    rows = evaluate_rows(load_rows(args.input))
    aggregate = summarize(rows)
    write_local_rows(args.local_output, rows)
    args.results.parent.mkdir(parents=True, exist_ok=True)
    args.results.write_text(json.dumps(aggregate, indent=2) + "\n", encoding="utf-8")
    print(f"Processed {len(rows)} rows; aggregate written to {args.results}")


if __name__ == "__main__":
    main()
