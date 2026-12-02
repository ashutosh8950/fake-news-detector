"""Validate the hand-built Indian cross-source evaluation CSV."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd

REQUIRED = ["id", "text", "label", "source_name", "url", "date", "language", "notes"]
VALID_LABELS = {"real", "false_claim"}


def normalized(value: object) -> str:
    return re.sub(r"\s+", " ", str(value).lower()).strip()


def validate(path: Path, allow_empty: bool = False, min_words: int = 40) -> int:
    problems: list[tuple[int | str, str]] = []
    if not path.exists():
        print(f"ERROR: file not found: {path}")
        return 1
    try:
        frame = pd.read_csv(path, keep_default_na=False)
    except Exception as exc:
        print(f"ERROR: could not read CSV: {exc}")
        return 1
    missing = [column for column in REQUIRED if column not in frame.columns]
    extra = [column for column in frame.columns if column not in REQUIRED]
    if missing:
        print(f"ERROR: missing required columns: {', '.join(missing)}")
    if extra:
        print(f"WARNING: extra columns ignored: {', '.join(extra)}")
    if missing:
        return 1
    if frame.empty and not allow_empty:
        print("PROBLEMS: 1")
        print("  file contains 0 data rows; use --allow-empty only for TEMPLATE.csv")
        return 1
    seen: dict[str, int] = {}
    for index, row in frame.iterrows():
        line = int(index) + 2
        text = normalized(row["text"])
        if not text:
            problems.append((line, "empty text"))
        if row["label"] not in VALID_LABELS:
            problems.append((line, f"invalid label {row['label']!r}"))
        if row["label"] == "real" and len(text.split()) < min_words:
            problems.append((line, f"real article has fewer than {min_words} words"))
        if not normalized(row["url"]):
            problems.append((line, "missing URL"))
        if not normalized(row["date"]):
            problems.append((line, "missing date"))
        if text in seen:
            problems.append(
                (line, f"duplicate normalized text; first occurrence is CSV line {seen[text]}")
            )
        elif text:
            seen[text] = line
    print(f"Rows checked: {len(frame)}")
    print(f"Unique normalized texts: {len(seen)}")
    if problems:
        print(f"PROBLEMS: {len(problems)}")
        for line, problem in problems:
            print(f"  line {line}: {problem}")
        return 1
    print("VALID: no problems found")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", type=Path)
    parser.add_argument("--allow-empty", action="store_true", help="Allow a zero-row template")
    parser.add_argument(
        "--min-words",
        type=int,
        default=40,
        help="Minimum words for real rows (default: 40)",
    )
    args = parser.parse_args()
    if args.min_words < 0:
        parser.error("--min-words must be non-negative")
    raise SystemExit(
        validate(args.csv, allow_empty=args.allow_empty, min_words=args.min_words)
    )


if __name__ == "__main__":
    main()
