import re
from pathlib import Path

ROOT = Path(__file__).parents[1]
INDEX = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
APP_JS = (ROOT / "frontend" / "app.js").read_text(encoding="utf-8")


def test_every_javascript_id_lookup_exists_in_index():
    ids = set(re.findall(r"\$\('([^']+)'\)", APP_JS))
    html_ids = set(re.findall(r'id=["\']([^"\']+)["\']', INDEX))
    assert ids - html_ids == set()


def test_monitoring_card_has_reset_copy_and_expected_fields():
    for element_id in (
        "monitoring-card",
        "metric-fact-check-requests",
        "metric-fact-check-cards",
        "metric-fact-check-reasons",
        "metric-analysis-latency",
        "metrics-reset-note",
    ):
        assert f'id="{element_id}"' in INDEX
    assert "Counters reset when the server restarts." in INDEX
    assert "fact_check_reasons" in APP_JS
