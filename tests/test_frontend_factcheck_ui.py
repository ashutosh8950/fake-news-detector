from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
APP_JS = (ROOT / "frontend" / "app.js").read_text(encoding="utf-8")
STYLE_CSS = (ROOT / "frontend" / "style.css").read_text(encoding="utf-8")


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
    assert "Matched on:" in fact_check_body
    assert "matched_terms" in fact_check_body


def test_frontend_assets_have_cache_busting_versions():
    assert '/static/app.js?v=' in INDEX
    assert '/static/response_contract.js?v=' in INDEX
    assert '/static/style.css?v=' in INDEX
    assert '/static/app.js?v=20261205-t1b' in INDEX
    assert '/static/style.css?v=20261205-t1b' in INDEX


def test_portfolio_theme_variables_and_motion_hooks_are_present():
    for value in ('#08050F', '#100A1C', '#171026', '#120C20', '#201135', '#E879F9', '#7C3AED'):
        assert value in STYLE_CSS
    assert 'background-size: 60px 60px' in STYLE_CSS
    assert 'grid-drift 20s linear infinite' in STYLE_CSS
    assert '#scroll-progress' in STYLE_CSS
    assert 'prefers-reduced-motion: reduce' in STYLE_CSS
    assert 'COUNT = window.matchMedia' in APP_JS
    assert 'packet.progress' in APP_JS


def test_theme_hover_and_reveal_rules_are_independent():
    glass_hover = STYLE_CSS[STYLE_CSS.index('.glass:hover'):STYLE_CSS.index('\n', STYLE_CSS.index('.glass:hover'))]
    assert 'transform' not in glass_hover
    assert 'header.navbar' not in glass_hover
    assert '.analyzer-card' not in glass_hover
    assert '.panel:not(.analyzer-card):hover' in STYLE_CSS
    reveal = STYLE_CSS[STYLE_CSS.index('.reveal {'):STYLE_CSS.index('@keyframes reveal-in')]
    assert 'transition' not in reveal
    assert 'transition-delay' not in reveal
    assert 'animation-delay: var(--delay, 0s)' in reveal
    assert 'ff8a5c' not in STYLE_CSS.lower()


def test_classifier_disclaimer_and_empty_reason_copy_are_present():
    assert "This score reflects writing style similarity to a news dataset (ISOT)" in INDEX
    assert "No existing fact-checks found for this text" in APP_JS
    assert "Fact-check lookup is not configured" in APP_JS
    assert "Lookup timed out" in APP_JS
    assert "http_" in APP_JS
    assert "parse_error" in APP_JS
    assert "data.fact_checks || { results: [] }" in APP_JS


def test_honest_copy_and_deep_unavailable_guard_are_present():
    assert "5 ML MODELS · ENSEMBLE VOTING · FACT-CHECK LOOKUP" in INDEX
    assert "writing-style similarity to a news dataset using five classic ML models" in INDEX
    assert "Ensemble runs all five classifiers." in INDEX
    assert "Random-split ISOT-style accuracy" in INDEX
    assert "Cross-source reality check" in INDEX
    assert "Trained on 2016" in INDEX
    assert "US-politics-heavy data" in INDEX
    assert "Style looks like: ${r.label}" in APP_JS
    assert "Related fact-check (different claim)" in APP_JS
    assert "no_relevant_matches" in APP_JS
    assert "setDeepAvailability(false)" in APP_JS
    assert "els.btnDeep.disabled = busy || els.btnDeep.dataset.available === 'false'" in APP_JS


def test_short_text_abstention_ui_is_present():
    assert "style_score_reliable" in APP_JS
    assert "Not enough text for a reliable style score" in APP_JS
    assert "Show raw scores (unreliable at this length)" in INDEX
    assert 'id="raw-score-details"' in INDEX
    assert "stat-abstained" in INDEX
    assert "state.stats.abstained" in APP_JS
    assert "const total = fake + real" in APP_JS
    assert "const classified = fake + real" in APP_JS
    assert "MIN_WORDS_FOR_STYLE_SCORE" in APP_JS
    assert "needs ${r.minWords}+ words" in APP_JS


def test_style_explanation_panel_and_caveat_are_present():
    assert 'id="style-explanation"' in INDEX
    assert 'id="style-explanation-body"' in INDEX
    assert "Why this style score? (Logistic Regression only)" in INDEX
    assert "This explains one of the five models. The verdict above combines all five." in APP_JS
    assert "renderStyleExplanation(r.styleScoreReliable ? r.styleExplanation : null)" in APP_JS
    assert "These are words the ISOT-trained model associates with fake or real news." in APP_JS
    assert "relative weight" in APP_JS


def test_empty_fact_check_state_does_not_render_secondary_note():
    start = APP_JS.index("function renderFactChecks")
    end = APP_JS.index("\nfunction setBusy", start)
    body = APP_JS[start:end]
    assert "if (results.length)" in body
    assert "factChecks.match_note" in body
