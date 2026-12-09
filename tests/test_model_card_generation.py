import re
from pathlib import Path

from docs.generate_evidence_table import (
    DEFAULT_SOURCES,
    load_sources,
    write_evidence_table,
    write_model_card,
)


def test_evidence_table_and_model_card_regenerate_without_row_data(tmp_path):
    data = load_sources(DEFAULT_SOURCES)
    evidence = tmp_path / "EVIDENCE_TABLE.md"
    card = tmp_path / "MODEL_CARD.md"
    write_evidence_table(evidence, data, DEFAULT_SOURCES)
    write_model_card(card, data, DEFAULT_SOURCES)

    assert "evaluation_results/phase2_calibration_report.json" in evidence.read_text(encoding="utf-8")
    assert "evaluation_results/group_aware_model_evaluation/v3/outer_test_metrics.json" in evidence.read_text(encoding="utf-8")
    assert "experiments/phase_e2/results/shortcut_test.json" in evidence.read_text(encoding="utf-8")
    assert "Production five-model ensemble" in evidence.read_text(encoding="utf-8")
    assert "Primary grouped in-domain" in card.read_text(encoding="utf-8")
    assert "Production pipeline (grouped held-out set)" in card.read_text(encoding="utf-8")
    assert "96.39% is the stricter nested v3 result" in card.read_text(encoding="utf-8")
    assert "TF-IDF/SVD fit on the 64% proper-fit partition" in card.read_text(encoding="utf-8")
    assert "same 3,653-row duplicate-aware grouped held-out set" in card.read_text(encoding="utf-8")
    assert "isotonic calibration; GBC with 200 trees" in card.read_text(encoding="utf-8")
    assert "neither measures real-world accuracy" in card.read_text(encoding="utf-8")
    assert "original random split" not in card.read_text(encoding="utf-8").lower()
    assert "96.47" not in card.read_text(encoding="utf-8")
    assert "96.47" not in (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
    assert "## Intended use" in card.read_text(encoding="utf-8")


def test_model_card_percentages_are_present_in_evidence_or_sources():
    root = Path(__file__).resolve().parents[1]
    card = (root / "docs/MODEL_CARD.md").read_text(encoding="utf-8")
    evidence = (root / "docs/EVIDENCE_TABLE.md").read_text(encoding="utf-8")
    source_text = "".join(path.read_text(encoding="utf-8") for path in DEFAULT_SOURCES.values())
    allowed = evidence + source_text
    percentages = [value for value in re.findall(r"\d+(?:\.\d+)?%", card) if value != "64%"]

    assert percentages
    assert all(value in allowed for value in percentages)
