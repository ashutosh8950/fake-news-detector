import json
import shutil
import subprocess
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
    assert "ratingTone(ratingText)" in APP_JS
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
    assert '/static/app.js?v=20261206-t5' in INDEX
    assert '/static/style.css?v=20261206-t5' in INDEX


def test_portfolio_theme_variables_and_motion_hooks_are_present():
    for value in ('#08050F', '#100A1C', '#171026', '#120C20', '#201135', '#E879F9', '#7C3AED'):
        assert value in STYLE_CSS
    assert 'background-size: 60px 60px' in STYLE_CSS
    assert 'grid-drift 20s linear infinite' in STYLE_CSS
    assert '#scroll-progress' in STYLE_CSS
    assert 'prefers-reduced-motion: reduce' in STYLE_CSS
    assert 'COUNT = window.matchMedia' in APP_JS
    assert 'packet.progress' in APP_JS


def test_theme_hover_and_workbench_motion_rules_are_independent():
    glass_hover = STYLE_CSS[STYLE_CSS.index('.glass:hover'):STYLE_CSS.index('\n', STYLE_CSS.index('.glass:hover'))]
    assert 'transform' not in glass_hover
    assert 'header.navbar' not in glass_hover
    assert '.analyzer-card' not in glass_hover
    assert '.panel:not(.analyzer-card):hover' in STYLE_CSS
    assert '.reveal {' not in STYLE_CSS
    assert 'initReveal' not in APP_JS
    assert '.analysis-ready .marked-word' in STYLE_CSS
    assert '.analysis-ready .ruler-dot' in STYLE_CSS
    assert '.marked-word, .ruler-dot, .result-instrument, .fact-checks' in STYLE_CSS
    assert 'ff8a5c' not in STYLE_CSS.lower()


def test_classifier_disclaimer_and_empty_reason_copy_are_present():
    assert "A writing-style match to one news dataset. It does not check facts." in INDEX
    assert "No existing fact-checks found for this text" in APP_JS
    assert "Fact-check lookup is not configured" in APP_JS
    assert "Lookup timed out" in APP_JS
    assert "http_" in APP_JS
    assert "parse_error" in APP_JS
    assert "data.fact_checks || { results: [] }" in APP_JS


def test_honest_copy_and_deep_unavailable_guard_are_present():
    assert "5 models · fact-check lookup" in INDEX
    assert "writing-style similarity to a news dataset using five classic ML models" in INDEX
    assert "Ensemble runs all five classifiers." in INDEX
    assert "Grouped held-out ISOT-style accuracy" in INDEX
    assert "Cross-source reality check" in INDEX
    assert "Trained on 2016" in INDEX
    assert "US-politics-heavy data" in INDEX
    assert "Reads like ${r.isFake ? 'fake news' : 'real news'}" in APP_JS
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
    assert "const total = fake + real" in APP_JS
    assert "MIN_WORDS_FOR_STYLE_SCORE" in APP_JS
    assert "Needs about ${r.minWords}+ words" in APP_JS


def test_workbench_is_safe_and_has_accessible_ruler():
    assert 'id="marked-text"' in INDEX
    assert 'id="ruler"' in INDEX
    assert 'role="img" aria-label="Real-like to fake-like model positions"' in INDEX
    start = APP_JS.index('function renderMarkedText')
    end = APP_JS.index('\nfunction renderRuler', start)
    assert 'innerHTML' not in APP_JS[start:end]
    assert 'document.createTextNode' in APP_JS[start:end]
    assert 'textContent = match[0]' in APP_JS[start:end]


def test_ruler_markup_and_css_contract_match():
    start = INDEX.index('<div class="ruler"')
    ruler = INDEX[start:INDEX.index('<details class="style-explanation"', start)]
    assert '<div class="ruler-axis">' in ruler
    assert ruler.index('<div class="ruler-axis">') < ruler.index('<div class="ruler-track">')
    assert ruler.index('<div class="ruler-axis">') < ruler.index('id="ruler-dots"')
    assert 'ruler-axis-labels' not in INDEX
    for class_name in ('ruler', 'ruler-axis', 'ruler-track', 'ruler-dots', 'ruler-end', 'ruler-model-list'):
        assert f'.{class_name}' in STYLE_CSS


def test_rating_tone_cases_are_defined():
    assert shutil.which('node')
    start = APP_JS.index('function ratingTone(text)')
    end = APP_JS.index('\n}\n\nfunction renderFactChecks', start) + 2
    function_source = APP_JS[start:end]
    cases = ['False', 'Accurate', 'No evidence supports this', 'Review pending', 'Half true', 'Partly true', 'Partially true', 'Mixed', 'Mixture', 'Mostly true', 'Misattributed', 'Outdated', 'Missing context', 'Unproven', 'Unsupported']
    script = function_source + f"\nconsole.log(JSON.stringify({json.dumps(cases)}.map(ratingTone)));"
    result = subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True)
    assert json.loads(result.stdout) == ['negative', 'positive', 'negative', 'neutral'] + ['neutral'] * 11


def test_short_rating_labels_use_sentence_or_tone_fallback():
    assert 'shortRatingLabel(ratingText)' in APP_JS
    assert 'Rating: ${ratingText || \'Rating unavailable\'}' in APP_JS
    start = APP_JS.index('function shortRatingLabel(text)')
    end = APP_JS.index('\n}\n\nfunction formatReviewDate', start) + 2
    function_source = APP_JS[start:end]
    rating_tone = APP_JS[APP_JS.index('function ratingTone(text)'):APP_JS.index('\n}\n\nfunction shortRatingLabel', APP_JS.index('function ratingTone(text)')) + 2]
    cases = [
        'This is not true. Covid-19 is caused by the SARS-CoV-2 virus.',
        'False',
        'Half true',
        'Mostly false but this has a very long explanation without a full stop',
        '',
    ]
    script = rating_tone + '\n' + function_source + f"\nconsole.log(JSON.stringify({json.dumps(cases)}.map(shortRatingLabel)));"
    result = subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True)
    assert json.loads(result.stdout) == ['This is not true', 'False', 'Half true', 'Disputed', 'Rating unavailable']


def test_long_rating_text_is_clamped_and_stamp_is_short():
    assert '.fact-check-rating' in STYLE_CSS
    assert '-webkit-line-clamp: 3' in STYLE_CSS
    assert 'white-space: nowrap' in STYLE_CSS
    assert 'max-width: calc(100% - 1.7rem)' in STYLE_CSS
    assert 'padding-bottom: 4.5rem' in STYLE_CSS


def test_review_date_formatter_uses_localized_short_date_and_fallbacks():
    start = APP_JS.index('function formatReviewDate(value)')
    end = APP_JS.index('\n}\n\nfunction renderFactChecks', start) + 2
    function_source = APP_JS[start:end]
    script = function_source + "\nconsole.log(JSON.stringify([formatReviewDate('2023-08-23'), formatReviewDate('not-a-date'), formatReviewDate('')]));"
    result = subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True)
    assert json.loads(result.stdout) == ['23 Aug 2023', 'not-a-date', 'Date unavailable']


def test_session_summary_replaces_stat_tiles():
    assert 'class="session-summary"' in INDEX
    assert 'id="stat-avg"' not in INDEX
    assert 'class="stat-card"' not in INDEX


def test_hero_demo_buttons_reuse_sample_and_analysis_flow():
    assert 'id="hero-sample-fake"' in INDEX
    assert 'id="hero-sample-real"' in INDEX
    assert "els.heroSampleFake.addEventListener('click', () => runSample('fake'))" in APP_JS
    assert "els.heroSampleReal.addEventListener('click', () => runSample('real'))" in APP_JS
    assert "loadSample(kind);" in APP_JS
    assert "await runAnalysis('ensemble');" in APP_JS
    assert "els.heroSampleFake.disabled = busy" in APP_JS


def test_honest_head_metadata_and_pill_are_present():
    description = "TruthScan scores whether an article's writing style resembles fake news from one dataset, using five calibrated models, and looks up existing fact-checks. It does not verify claims."
    assert f'<meta name="description" content="{description}"' in INDEX
    assert '<meta property="og:type" content="website"' in INDEX
    assert '<meta property="og:title" content="TruthScan: fake news style detector"' in INDEX
    assert f'<meta property="og:description" content="{description}"' in INDEX
    assert '<meta property="og:url" content="https://truthscan-fake-news-detector.onrender.com/"' in INDEX
    assert '<meta name="twitter:card" content="summary_large_image"' in INDEX
    assert 'og:image: add after the screenshot is committed' not in INDEX


def test_share_image_metadata_and_hidden_deep_analysis():
    image = 'https://truthscan-fake-news-detector.onrender.com/static/og-image.png'
    assert f'<meta property="og:image" content="{image}"' in INDEX
    assert '<meta property="og:image:width" content="1200"' in INDEX
    assert '<meta property="og:image:height" content="630"' in INDEX
    assert '<meta property="og:image:alt" content="TruthScan result screen with highlighted driver words, a model ruler and a verdict"' in INDEX
    assert '<meta name="twitter:card" content="summary_large_image"' in INDEX
    assert f'<meta name="twitter:image" content="{image}"' in INDEX
    assert 'id="btn-deep" data-mode="deep" hidden' in INDEX
    assert 'id="deep-status"' in INDEX
    assert 'els.btnDeep.hidden = !available' in APP_JS
    assert 'els.deepStatus.hidden = true' in APP_JS
    assert 'Deep analysis integration available' not in INDEX


def test_polish_spacing_and_dark_case_card_styles_are_present():
    assert '.style-explanation { margin: 16px 0 12px' in STYLE_CSS
    assert '.case-card { position: relative' in STYLE_CSS
    assert 'background: var(--surface-2)' in STYLE_CSS
    assert '[data-theme="light"] .case-card' in STYLE_CSS
    assert '.ruler-end { position: absolute; top: 104px' in STYLE_CSS
    assert '.ruler-dots { position: absolute; inset: 0' in STYLE_CSS


def test_ruler_close_dots_zigzag_and_keep_ensemble_on_track():
    assert 'const zigzag = [-16, 16, -32, 32]' in APP_JS
    assert "dot.classList.contains('ensemble-dot')" in APP_JS
    assert "dot.style.setProperty('--dot-stack', '0px')" in APP_JS
    assert 'const clamped = Math.max(minOffset, Math.min(maxOffset, desired));' in APP_JS
    assert 'height: 124px' in STYLE_CSS
    assert 'top: 45px' in STYLE_CSS
    assert 'top: 39px' in STYLE_CSS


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
