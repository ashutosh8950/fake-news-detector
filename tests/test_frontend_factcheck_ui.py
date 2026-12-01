from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
APP_JS = (ROOT / "frontend" / "app.js").read_text(encoding="utf-8")


def test_fact_check_opt_in_and_privacy_copy_are_present():
    assert 'id="include-fact-checks"' in INDEX
    assert "Key claim sentences are sent to Google's Fact Check API." in INDEX
    assert "include_fact_checks: mode === 'ensemble'" in APP_JS


def test_fact_check_rendering_uses_text_content_and_safe_links():
    assert "renderFactChecks(r.factChecks)" in APP_JS
    assert "textContent = item.claim_text" in APP_JS
    assert "textContent = item.textual_rating" in APP_JS
    assert "rel = 'noopener noreferrer'" in APP_JS
    start = APP_JS.index("function renderFactChecks")
    end = APP_JS.index("\nfunction setBusy", start)
    fact_check_body = APP_JS[start:end]
    assert "innerHTML" not in fact_check_body
    assert "factChecks: $('fact-checks')" in APP_JS
    assert "Fact-check results could not be displayed" in fact_check_body


def test_frontend_assets_have_cache_busting_versions():
    assert '/static/app.js?v=' in INDEX
    assert '/static/response_contract.js?v=' in INDEX
    assert '/static/style.css?v=' in INDEX


def test_classifier_disclaimer_and_empty_reason_copy_are_present():
    assert "This score reflects writing style similarity to a news dataset (ISOT)" in INDEX
    assert "No existing fact-checks found for this text" in APP_JS
    assert "Fact-check lookup is not configured" in APP_JS
    assert "Lookup timed out" in APP_JS
    assert "http_" in APP_JS
    assert "parse_error" in APP_JS
    assert "data.fact_checks || { results: [] }" in APP_JS
