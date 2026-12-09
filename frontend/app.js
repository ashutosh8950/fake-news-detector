/* ═══════════════════════════════════════════════════════════════════════════
   TruthScan Dashboard (vanilla JS, no dependencies)
   ═══════════════════════════════════════════════════════════════════════════ */
'use strict';

const API_BASE = '';           // same origin — FastAPI serves API + static files
const HEALTH_INTERVAL_MS = 30000;
const HEALTH_REQUEST_TIMEOUT_MS = 10000;
const HEALTH_RETRY_DELAY_MS = 3000;
const HEALTH_FAILURE_THRESHOLD = 2;
const HISTORY_LIMIT = 10;
const MIN_WORDS_FOR_STYLE_SCORE = 100;
let consecutiveHealthFailures = 0;

const STORAGE = {
  history: 'truthscan.history',
  stats:   'truthscan.stats',
  theme:   'truthscan.theme',
};

// Privacy boundary: retire the legacy content-bearing history key without
// clearing unrelated application preferences or storage entries.
localStorage.removeItem(STORAGE.history);

const SAMPLES = {
  fake: {
    title: 'BREAKING: Scientists Confirm 5G Towers Spread COVID-19',
    text: 'A leaked internal document from a top research institute has confirmed what many conspiracy theorists have been saying for months: 5G cellular towers are being used to spread the COVID-19 virus through electromagnetic frequencies. The document, obtained by whistleblowers inside the global health establishment, shows that government officials have been covering up the link between 5G rollout and pandemic spread. Thousands of protesters gathered outside telecom company headquarters demanding immediate shutdown of all 5G towers. Meanwhile, social media has exploded with videos showing birds dropping dead near newly activated towers. The mainstream media continues to suppress this information, but the truth is finally getting out.',
  },
  real: {
    title: 'Federal Reserve Holds Interest Rates Steady, Signals Patience on Cuts',
    text: 'The Federal Reserve left its benchmark interest rate unchanged on Wednesday, holding the federal funds rate in a range of 5.25% to 5.5% for the sixth consecutive meeting. In a statement following the two-day policy meeting, officials said inflation had eased over the past year but remained elevated, and that they did not expect it would be appropriate to reduce rates until they had gained greater confidence that inflation is moving sustainably toward the 2 percent objective. Chair Jerome Powell told reporters that recent data had not given policymakers greater confidence and that achieving that confidence would likely take longer than previously expected. Markets had largely anticipated the decision.',
  },
};

const ICONS = {
  fake: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6L6 18M6 6l12 12"/></svg>',
  real: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6L9 17l-5-5"/></svg>',
};

// ── State ────────────────────────────────────────────────────────────────────
const state = {
  // History is session-only. Submitted article/title content must not be
  // restored from browser storage on a later visit.
  history: [],
  stats:   loadJSON(STORAGE.stats, { total: 0, fake: 0, real: 0, abstained: 0, confidenceSum: 0 }),
  theme:   localStorage.getItem(STORAGE.theme) || 'dark',
  busy:    false,
  modelInfo: null,
};
const markedTextState = { text: '', explanation: null, expanded: false };

function loadJSON(key, fallback) {
  try { return JSON.parse(localStorage.getItem(key)) ?? fallback; }
  catch { return fallback; }
}
function saveJSON(key, value) { localStorage.setItem(key, JSON.stringify(value)); }

// ── DOM ──────────────────────────────────────────────────────────────────────
const $ = (id) => document.getElementById(id);
const els = {
  statusDot:   $('status-dot'),
  statusText:  $('status-text'),
  statusPill:  $('status-pill'),
  themeToggle: $('theme-toggle'),
  menuToggle:  $('menu-toggle'),
  navLinks:    document.querySelector('.nav-links'),

  statTotal: $('stat-total'),
  statFake:  $('stat-fake'),
  statReal:  $('stat-real'),
  statAbstained: $('stat-abstained'),
  monitoringStatus: $('monitoring-status'),
  metricFactCheckRequests: $('metric-fact-check-requests'),
  metricFactCheckCards: $('metric-fact-check-cards'),
  metricFactCheckReasons: $('metric-fact-check-reasons'),
  metricAnalysisLatency: $('metric-analysis-latency'),
  metricsResetNote: $('metrics-reset-note'),
  monitoringCard: $('monitoring-card'),

  form:       $('analyze-form'),
  headline:   $('headline'),
  article:    $('article'),
  charCount:  $('char-count'),
  clearForm:  $('clear-form'),
  sampleFake: $('sample-fake'),
  sampleReal: $('sample-real'),
  heroSampleFake: $('hero-sample-fake'),
  heroSampleReal: $('hero-sample-real'),
  includeFactChecks: $('include-fact-checks'),
  btnEnsemble: $('btn-ensemble'),
  btnDeep:     $('btn-deep'),
  deepStatus:  $('deep-status'),
  errorBox:   $('error-box'),
  errorMsg:   $('error-msg'),

  loader:     $('loader'),
  loaderText: $('loader-text'),
  results:    $('results'),
  workbench:  $('workbench'),
  markedText: $('marked-text'),
  markedTextCount: $('marked-text-count'),
  markedTextNote: $('marked-text-note'),
  showFullText: $('show-full-text'),
  markLegend: $('mark-legend'),
  factChecks: $('fact-checks'),
  styleExplanation: $('style-explanation'),
  styleExplanationBody: $('style-explanation-body'),
  verdict:    $('verdict'),
  verdictMode: $('verdict-mode'),
  verdictLabel: $('verdict-label'),
  verdictConfidence: $('verdict-confidence'),
  verdictSub:  $('verdict-sub'),
  ruler: $('ruler'),
  rulerDots: $('ruler-dots'),
  rulerModelList: $('ruler-model-list'),
  breakdown:  $('breakdown'),
  modelBars:  $('model-bars'),
  modelBarsRaw: $('model-bars-raw'),
  rawScoreDetails: $('raw-score-details'),
  procTime:   $('proc-time'),

  donut:        $('donut'),
  donutValue:   $('donut-value'),
  donutCaption: $('donut-caption'),
  donutTotal:   $('donut-total'),
  legendFake:   $('legend-fake'),
  legendReal:   $('legend-real'),
  barChartBars: $('bar-chart-bars'),

  modelsGrid:   $('models-grid'),
  ensembleAccuracy: $('ensemble-accuracy'),
  historyList:  $('history-list'),
  clearHistory: $('clear-history'),
};

// ── Init ─────────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  applyTheme(state.theme, false);
  initParticles();
  bindEvents();
  renderStats();
  renderCharts();
  renderHistory();
  initScrollProgress();
  checkHealth();
  loadMetrics();
  loadModelInfo();
  setDeepAvailability(false);
  setInterval(checkHealth, HEALTH_INTERVAL_MS);
  initScrollSpy();
});

// ── Events ───────────────────────────────────────────────────────────────────
function bindEvents() {
  els.form.addEventListener('submit', (e) => { e.preventDefault(); runAnalysis('ensemble'); });
  els.btnDeep.addEventListener('click', () => runAnalysis('deep'));

  els.article.addEventListener('input', updateCharCount);
  els.clearForm.addEventListener('click', () => {
    els.headline.value = '';
    els.article.value = '';
    updateCharCount();
    hideError();
    els.results.hidden = true;
  });
  els.sampleFake.addEventListener('click', () => loadSample('fake'));
  els.sampleReal.addEventListener('click', () => loadSample('real'));
  els.heroSampleFake.addEventListener('click', () => runSample('fake'));
  els.heroSampleReal.addEventListener('click', () => runSample('real'));
  els.clearHistory.addEventListener('click', clearHistory);
  els.showFullText.addEventListener('click', () => {
    markedTextState.expanded = !markedTextState.expanded;
    renderMarkedText(markedTextState.text, markedTextState.explanation);
  });

  els.themeToggle.addEventListener('click', () => applyTheme(state.theme === 'dark' ? 'light' : 'dark', true));

  els.menuToggle.addEventListener('click', () => {
    const open = els.navLinks.classList.toggle('open');
    els.menuToggle.setAttribute('aria-expanded', String(open));
  });
  els.navLinks.addEventListener('click', (e) => {
    if (e.target.matches('.nav-link')) {
      els.navLinks.classList.remove('open');
      els.menuToggle.setAttribute('aria-expanded', 'false');
    }
  });
}

function updateCharCount() {
  const n = els.article.value.length;
  els.charCount.textContent = `${n.toLocaleString()} character${n === 1 ? '' : 's'}`;
}

function loadSample(kind) {
  els.headline.value = SAMPLES[kind].title;
  els.article.value = SAMPLES[kind].text;
  updateCharCount();
  hideError();
  els.article.focus();
}

async function runSample(kind) {
  if (state.busy) return;
  loadSample(kind);
  await runAnalysis('ensemble');
  if (!els.results.hidden) els.results.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

// ── Theme ────────────────────────────────────────────────────────────────────
function applyTheme(theme, persist) {
  state.theme = theme;
  document.documentElement.setAttribute('data-theme', theme);
  if (persist) localStorage.setItem(STORAGE.theme, theme);
}

// ── Scroll spy for nav links ─────────────────────────────────────────────────
function initScrollSpy() {
  const links = [...document.querySelectorAll('.nav-link[href^="#"]')];
  const sections = links.map((l) => document.querySelector(l.getAttribute('href'))).filter(Boolean);
  if (!('IntersectionObserver' in window) || !sections.length) return;

  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      links.forEach((l) => l.classList.toggle('active', l.getAttribute('href') === `#${entry.target.id}`));
    });
  }, { rootMargin: '-40% 0px -55% 0px' });
  sections.forEach((s) => observer.observe(s));
}

function initScrollProgress() {
  const progress = $('scroll-progress');
  if (!progress) return;
  const update = () => {
    const scrollable = document.documentElement.scrollHeight - window.innerHeight;
    const ratio = scrollable > 0 ? window.scrollY / scrollable : 0;
    progress.style.width = `${Math.min(100, Math.max(0, ratio * 100))}%`;
  };
  document.addEventListener('scroll', update, { passive: true });
  window.addEventListener('resize', update);
  update();
}

// ── Health ───────────────────────────────────────────────────────────────────
async function checkHealth() {
  let data;
  try {
    data = await fetchHealthStatus();
  } catch {
    await new Promise((resolve) => setTimeout(resolve, HEALTH_RETRY_DELAY_MS));
    try {
      data = await fetchHealthStatus();
    } catch {
      consecutiveHealthFailures += 1;
      if (consecutiveHealthFailures >= HEALTH_FAILURE_THRESHOLD) {
        setStatus('offline', 'API Offline');
      }
      return;
    }
  }

  consecutiveHealthFailures = 0;
  if (data.status === 'ok' && data.models_loaded) {
    setStatus('online', 'API Online');
    if (!state.modelInfo) loadModelInfo();
  } else if (data.status === 'not_ready' && data.models_loaded === false) {
    setStatus('loading', 'API available · models unavailable');
  } else {
    setStatus('loading', 'Loading models…');
  }
}

async function fetchHealthStatus() {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), HEALTH_REQUEST_TIMEOUT_MS);
  try {
    const res = await fetch(`${API_BASE}/health`, {
      cache: 'no-store',
      signal: controller.signal,
    });
    const data = await res.json();
    if (!res.ok && !(data.status === 'not_ready' && data.models_loaded === false)) {
      throw new Error(`Health check failed with status ${res.status}`);
    }
    return data;
  } finally {
    clearTimeout(timeoutId);
  }
}

function setStatus(kind, text) {
  els.statusDot.className = `status-dot ${kind}`;
  els.statusText.textContent = text;
  els.statusPill.title = text;
}

async function loadMetrics() {
  try {
    const res = await fetch(`${API_BASE}/metrics`, { cache: 'no-store' });
    if (!res.ok) return;
    renderMonitoringMetrics(await res.json());
  } catch {
    // Metrics are optional and must not affect the analysis experience.
  }
}

function renderMonitoringMetrics(data) {
  const reasons = data.fact_check_reasons || {};
  const reasonOrder = [
    'no_matches', 'no_relevant_matches', 'timeout', 'http_*',
    'error', 'no_api_key', 'parse_error', 'no_claims', 'results', 'other',
  ];
  els.monitoringCard.hidden = false;
  els.monitoringStatus.textContent = 'Live in-memory counters';
  els.metricFactCheckRequests.textContent = String(data.fact_check_requests ?? 0);
  els.metricFactCheckCards.textContent = String(data.fact_check_cards ?? 0);
  els.metricFactCheckReasons.textContent = reasonOrder.map((reason) => `${reason}: ${reasons[reason] ?? 0}`).join(' · ');
  const median = data.latency_median_ms;
  const p95 = data.latency_p95_ms;
  els.metricAnalysisLatency.textContent = median == null || p95 == null
    ? 'No completed analyses'
    : `${median} ms median · ${p95} ms p95`;
  els.metricsResetNote.textContent = data.metrics_note || 'Counters reset when the server restarts.';
}

// ── Model info ───────────────────────────────────────────────────────────────
async function loadModelInfo() {
  try {
    const res = await fetch(`${API_BASE}/models/info`);
    if (!res.ok) {
      if (res.status === 503) {
        throw new Error('MODEL_UNAVAILABLE');
      }
      throw new Error('MODEL_INFO_UNAVAILABLE');
    }
    state.modelInfo = await res.json();
    renderModelCards(state.modelInfo);
  } catch (err) {
    if (!state.modelInfo) {
      const message = err?.message === 'MODEL_UNAVAILABLE'
        ? 'Model metrics unavailable — trusted model artifacts are not ready.'
        : 'Model metrics unavailable — the API may be offline or still starting. Retry when it is available.';
      els.modelsGrid.innerHTML = `<div class="models-error">${message}</div>`;
    }
  }
}

function renderModelCards(info) {
  const ensemble = info.ensemble;
  if (els.ensembleAccuracy) {
    els.ensembleAccuracy.textContent = ensemble && Number.isFinite(Number(ensemble.accuracy))
      ? `5-model ensemble accuracy: ${fmtPct2(ensemble.accuracy)}`
      : '5-model ensemble accuracy: unavailable';
  }

  const entries = Object.entries(info).filter(([key, m]) =>
    key !== 'ensemble' && m && typeof m === 'object' && 'accuracy' in m
  );
  if (!entries.length) {
    els.modelsGrid.innerHTML = '<div class="models-error">No model metrics reported.</div>';
    return;
  }
  entries.sort((a, b) => (b[1].accuracy ?? 0) - (a[1].accuracy ?? 0));

  els.modelsGrid.innerHTML = entries.map(([key, m], i) => {
    const brierScore = Number(m.brier_score);
    return `
      <article class="model-card glass" style="--delay:${i * 0.08}s">
        <div class="model-card-head">
          <div>
            <div class="model-card-name">${escapeHtml(m.name || key)}</div>
            <div class="model-card-key">${escapeHtml(key)}</div>
          </div>
          <div class="model-acc">
            <strong data-count="${num(m.accuracy)}" data-suffix="%">0%</strong>
            <small title="Measured on a grouped held-out set the models did not train on. In-domain accuracy, not real-world accuracy.">on grouped ISOT-style held-out set</small>
          </div>
        </div>
        <div class="metric-list">
          <div class="metric metric-single">
            <span>Brier score</span>
            <span class="metric-value">${Number.isFinite(brierScore) ? brierScore.toFixed(4) : 'n/a'}</span>
          </div>
        </div>
      </article>`;
  }).join('');

  requestAnimationFrame(() => {
    els.modelsGrid.querySelectorAll('.metric-fill').forEach((el) => { el.style.width = `${el.dataset.width}%`; });
    els.modelsGrid.querySelectorAll('[data-count]').forEach((el) => animateCount(el, Number(el.dataset.count), 1200, '%', 1));
  });
}

// ── Analysis ─────────────────────────────────────────────────────────────────
async function runAnalysis(mode) {
  if (state.busy) return;
  const text = els.article.value.trim();
  const title = els.headline.value.trim();

  if (text.length < 20) {
    showError('Please enter at least 20 characters of article text.');
    els.article.focus();
    return;
  }
  hideError();
  setBusy(true, mode);

  const endpoint = mode === 'deep' ? '/analyze/deep' : '/analyze';
  try {
    const res = await fetch(`${API_BASE}${endpoint}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        text,
        title,
        include_fact_checks: mode === 'ensemble' && els.includeFactChecks.checked,
      }),
    });
    if (!res.ok) {
      if (mode === 'deep' && res.status === 503) {
        setDeepAvailability(false);
        hideError();
        return;
      }
      const err = await res.json().catch(() => ({}));
      if (res.status === 429 || err.error === 'rate_limited') {
        const retryAfter = Number(err.retry_after_seconds);
        const waitMessage = Number.isFinite(retryAfter) && retryAfter > 0
          ? ` Please wait ${retryAfter} seconds and try again.`
          : ' Please wait a moment and try again.';
        throw new Error(`You're sending requests too quickly.${waitMessage}`);
      }
      const detail = Array.isArray(err.detail) ? err.detail.map((d) => d.msg).join(', ') : err.detail;
      throw new Error(detail || `Server responded with ${res.status}`);
    }
    const data = await res.json();
    if (!window.TruthScanResponseContract || !window.TruthScanResponseContract.validate(mode, data)) {
      throw new Error('The API returned an invalid response. Please try again.');
    }
    const result = normalizeResult(mode, data);
    result.sourceText = [title, text].filter(Boolean).join('\n\n');
    renderResult(result);
    recordAnalysis(result);
  } catch (err) {
    showError(err.message || 'Could not reach the API. Is the server running?');
  } finally {
    setBusy(false, mode);
  }
}

/** Convert both /analyze and /analyze/deep payloads into one shape. */
function normalizeResult(mode, data) {
  if (mode === 'deep') {
    const label = String(data.label || '').toUpperCase();
    return {
      mode,
      isFake: label === 'FAKE',
      label: label || 'UNKNOWN',
      confidence: num(data.confidence),
      processingMs: data.processing_time_ms,
      factChecks: null,
      styleScoreReliable: true,
      styleScoreNote: '',
      minWords: MIN_WORDS_FOR_STYLE_SCORE,
      wordCount: null,
      models: [{ key: 'deep-model', name: 'Deep model', isFake: label === 'FAKE', label: data.label, confidence: num(data.confidence) }],
      subtitle: 'Deep model analysis',
    };
  }
  const models = Object.entries(data.models || {}).map(([key, m]) => ({
    key, name: m.name || key, isFake: !!m.is_fake, label: m.label, confidence: num(m.confidence),
  }));
  return {
    mode,
    isFake: !!data.ensemble_is_fake,
    label: String(data.ensemble_label || (data.ensemble_is_fake ? 'FAKE' : 'REAL')).toUpperCase(),
    confidence: num(data.overall_confidence),
    processingMs: data.processing_time_ms,
    factChecks: data.fact_checks || { results: [] },
    styleExplanation: data.style_explanation || null,
    styleScoreReliable: data.style_score_reliable !== false,
    styleScoreNote: data.style_score_note || '',
    minWords: Number(data.style_min_words) || MIN_WORDS_FOR_STYLE_SCORE,
    wordCount: Number.isFinite(Number(data.word_count)) ? Number(data.word_count) : null,
    models,
    subtitle: data.ensemble_is_fake
      ? `${data.fake_votes} of ${data.total_models} models flagged this as fake`
      : `${data.real_votes} of ${data.total_models} models classified this as real`,
  };
}

function renderResult(r) {
  const abstained = r.styleScoreReliable === false;
  const cls = r.isFake ? 'is-fake' : 'is-real';

  els.verdict.className = `verdict ${abstained ? 'is-abstained' : cls}`;
  els.verdictMode.textContent = abstained
    ? 'Style score withheld'
    : (r.mode === 'deep' ? 'Deep model verdict' : 'Ensemble verdict');
  els.verdictLabel.textContent = abstained
    ? 'Not enough text for a reliable style score'
    : `Reads like ${r.isFake ? 'fake news' : 'real news'}`;
  els.verdictConfidence.textContent = abstained ? '' : `Confidence ${fmtPct(r.confidence)}`;
  els.verdictSub.textContent = abstained
    ? `Too short for a reliable style score. Needs about ${r.minWords}+ words${r.wordCount == null ? '' : `; this text has ${r.wordCount} words`}.`
    : r.subtitle;
  markedTextState.text = r.sourceText || '';
  markedTextState.explanation = r.styleScoreReliable ? r.styleExplanation : null;
  markedTextState.expanded = false;
  renderMarkedText(markedTextState.text, markedTextState.explanation);
  renderFactChecks(r.factChecks);
  renderStyleExplanation(r.styleScoreReliable ? r.styleExplanation : null);
  renderRuler(r);

  // per-model breakdown
  const info = state.modelInfo || {};
  const bars = r.models.map((m, i) => {
    const acc = info[m.key]?.accuracy;
    const mcls = m.isFake ? 'fake' : 'real';
    return `
      <div class="model-bar" style="--delay:${i * 0.08}s">
        <div class="model-bar-name">
          <strong>${escapeHtml(m.name)}</strong>
          <small title="Measured on a grouped held-out set the models did not train on. In-domain accuracy, not real-world accuracy.">${acc != null ? `${fmtPct(acc)} on grouped ISOT-style held-out set` : 'accuracy n/a'}</small>
        </div>
        <div class="model-bar-track"><div class="model-bar-fill ${mcls}" data-width="${m.confidence}"></div></div>
        <div class="model-bar-value">
          <strong>${fmtPct(m.confidence)}</strong>
          <span class="tag ${mcls}">${escapeHtml(m.label || (m.isFake ? 'Fake' : 'Real'))}</span>
        </div>
      </div>`;
  }).join('');
  els.modelBars.replaceChildren();
  els.modelBarsRaw.innerHTML = abstained ? bars : '';
  els.rawScoreDetails.hidden = !abstained;
  els.procTime.textContent = r.processingMs != null ? `processed in ${r.processingMs} ms` : '';

  els.results.hidden = false;
  els.results.classList.remove('analysis-ready');
  requestAnimationFrame(() => {
    els.modelBarsRaw.querySelectorAll('.model-bar-fill').forEach((el) => { el.style.width = `${el.dataset.width}%`; });
    const activate = () => els.results.classList.add('analysis-ready');
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) activate();
    else requestAnimationFrame(activate);
  });
  els.results.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function renderMarkedText(text, explanation) {
  const maxChars = 3000;
  const fullText = String(text || '');
  const shownText = markedTextState.expanded ? fullText : fullText.slice(0, maxChars);
  const truncated = fullText.length > maxChars && !markedTextState.expanded;
  els.markedText.replaceChildren();
  els.markedTextCount.textContent = fullText.length > maxChars
    ? `${shownText.length.toLocaleString()} of ${fullText.length.toLocaleString()} characters`
    : `${fullText.length.toLocaleString()} characters`;
  els.showFullText.hidden = fullText.length <= maxChars;
  els.showFullText.textContent = markedTextState.expanded ? 'Show less' : 'Show full text';
  els.markedTextNote.textContent = explanation
    ? 'Underlines show words associated with each direction by the Logistic Regression model.'
    : 'No style explanation is available, so the text is shown without markers.';
  els.markLegend.hidden = !explanation;

  if (!explanation) {
    els.markedText.append(document.createTextNode(shownText));
    return;
  }
  const terms = new Map();
  [['fake', explanation.fake], ['real', explanation.real]].forEach(([direction, items]) => {
    (Array.isArray(items) ? items : []).forEach((item) => {
      const words = String(item.term || '').match(/[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*/g) || [];
      words.forEach((word) => {
        const key = word.toLowerCase();
        if (!terms.has(key)) terms.set(key, { direction, weight: Number(item.relative_weight) });
      });
    });
  });
  const tokenPattern = /[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*/g;
  let cursor = 0;
  let match;
  while ((match = tokenPattern.exec(shownText)) !== null) {
    if (match.index > cursor) els.markedText.append(document.createTextNode(shownText.slice(cursor, match.index)));
    const term = terms.get(match[0].toLowerCase());
    if (!term) {
      els.markedText.append(document.createTextNode(match[0]));
    } else {
      const span = document.createElement('span');
      span.className = `marked-word ${term.direction}-push`;
      span.textContent = match[0];
      const weight = Number.isFinite(term.weight) ? `${(term.weight * 100).toFixed(1)}% relative weight` : 'relative weight unavailable';
      span.title = `${term.direction === 'fake' ? 'Fake' : 'Real'}-pushing word · ${weight}`;
      span.style.setProperty('--mark-delay', `${Math.min(cursor / 20, 600)}ms`);
      els.markedText.append(span);
    }
    cursor = match.index + match[0].length;
  }
  if (cursor < shownText.length) els.markedText.append(document.createTextNode(shownText.slice(cursor)));
  if (truncated) els.markedTextNote.textContent += ' Showing the first 3,000 characters.';
}

function renderRuler(r) {
  const abstained = r.styleScoreReliable === false;
  els.ruler.hidden = abstained;
  els.rulerDots.replaceChildren();
  els.rulerModelList.replaceChildren();
  if (abstained) return;
  const points = [{ name: 'Ensemble', value: r.isFake ? r.confidence : 100 - r.confidence, ensemble: true },
    ...r.models.map((model) => ({
      name: model.name,
      value: model.isFake ? model.confidence : 100 - model.confidence,
    }))];
  const describe = points.map((point) => `${point.name} ${fmtPct(point.value)}`).join(', ');
  els.ruler.setAttribute('aria-label', `Real-like at 0 percent, Fake-like at 100 percent. ${describe}`);
  points.forEach((point) => {
    const value = Math.min(100, Math.max(0, Number(point.value) || 0));
    const dot = document.createElement('span');
    dot.className = `ruler-dot ${point.ensemble ? 'ensemble-dot' : ''}`;
    dot.style.setProperty('--dot-position', `${value}%`);
    dot.dataset.value = String(value);
    dot.title = `${point.name}: ${fmtPct(value)} fake probability`;
    dot.setAttribute('aria-hidden', 'true');
    els.rulerDots.append(dot);
    const row = document.createElement('div');
    row.className = 'ruler-model-row';
    const name = document.createElement('span');
    name.textContent = point.name;
    const score = document.createElement('strong');
    score.textContent = fmtPct(value);
    row.append(name, score);
    els.rulerModelList.append(row);
  });
  requestAnimationFrame(() => {
    const axis = els.ruler.querySelector('.ruler-axis');
    if (!axis) return;
    const width = axis.clientWidth;
    const dots = [...els.rulerDots.querySelectorAll('.ruler-dot')]
      .sort((a, b) => Number(a.dataset.value) - Number(b.dataset.value));
    let previous = null;
    let closeIndex = 0;
    const zigzag = [-16, 16, -32, 32];
    dots.forEach((dot) => {
      const value = Number(dot.dataset.value);
      const close = previous !== null && Math.abs(value - previous) * width / 100 < 14;
      if (dot.classList.contains('ensemble-dot')) {
        closeIndex = close ? closeIndex : 0;
        dot.style.setProperty('--dot-stack', '0px');
      } else {
        const desired = close ? zigzag[closeIndex % zigzag.length] : 0;
        closeIndex = close ? closeIndex + 1 : 0;
        const baseTop = 45;
        const minOffset = -baseTop + 1;
        const maxOffset = axis.clientHeight - baseTop - dot.offsetHeight - 1;
        const clamped = Math.max(minOffset, Math.min(maxOffset, desired));
        dot.style.setProperty('--dot-stack', `${clamped}px`);
      }
      previous = value;
    });
  });
}

function renderStyleExplanation(explanation) {
  const panel = els.styleExplanation;
  const body = els.styleExplanationBody;
  if (!panel || !body) return;
  panel.hidden = true;
  panel.open = false;
  body.replaceChildren();
  if (!explanation) return;

  const caveat = document.createElement('p');
  caveat.className = 'style-explanation-caveat';
  const scope = document.createElement('p');
  scope.textContent = 'This explains one of the five models. The verdict above combines all five.';
  body.append(scope);
  caveat.textContent = 'These are words the ISOT-trained model associates with fake or real news. They reflect habits of that dataset (e.g. wire-service wording), not whether the claim is true.';
  body.append(caveat);
  [['fake', 'Pushes toward fake'], ['real', 'Pushes toward real']].forEach(([direction, label]) => {
    const items = Array.isArray(explanation[direction]) ? explanation[direction] : [];
    const section = document.createElement('div');
    section.className = 'style-explanation-group';
    const heading = document.createElement('strong');
    heading.textContent = label;
    section.append(heading);
    const list = document.createElement('ul');
    items.forEach((item) => {
      const entry = document.createElement('li');
      const weight = Number(item.relative_weight);
      entry.textContent = `${item.term || 'unknown'} (${Number.isFinite(weight) ? `${(weight * 100).toFixed(1)}% relative weight` : 'weight unavailable'})`;
      list.append(entry);
    });
    section.append(list);
    body.append(section);
  });
  panel.hidden = false;
}

function factCheckReason(reason) {
  const messages = {
    no_matches: 'No existing fact-checks found for this text. That does not mean it is true.',
    no_api_key: 'Fact-check lookup is not configured.',
    timeout: 'Lookup timed out.',
    no_claims: 'No claim-like sentences were found to look up.',
    no_relevant_matches: 'No closely matching fact-checks found.',
  };
  if (messages[reason]) return messages[reason];
  if (reason && String(reason).startsWith('http_')) return 'The fact-check service returned an HTTP error.';
  if (reason === 'parse_error' || reason === 'error') return 'The fact-check lookup returned an error.';
  return 'No existing fact-checks were returned.';
}

function ratingTone(text) {
  const value = String(text || '').toLowerCase();
  const negative = /\b(false|fake|misleading|incorrect|not true|no evidence|no link|pants on fire)\b/.test(value);
  if (negative) return 'negative';
  if (/\bhalf true\b|\bpartly true\b|\bpartially true\b|\bmixed\b|\bmixture\b|\bmostly true\b|\bmisattributed\b|\boutdated\b|\bmissing context\b|\bunproven\b|\bunsupported\b/.test(value)) return 'neutral';
  if (/\b(true|correct|accurate)\b/.test(value)) return 'positive';
  return 'neutral';
}

function shortRatingLabel(text) {
  const raw = String(text || '').trim();
  if (!raw) return 'Rating unavailable';
  const firstSentence = raw.split(/[.!?]/, 1)[0].trim();
  if (firstSentence.length <= 24) return firstSentence || raw;
  const tone = ratingTone(raw);
  return tone === 'negative' ? 'Disputed' : tone === 'positive' ? 'Supported' : 'Mixed or unclear';
}

function formatReviewDate(value) {
  const raw = String(value || '').trim();
  if (!raw) return 'Date unavailable';
  const parsed = new Date(raw);
  if (Number.isNaN(parsed.getTime())) return raw;
  return new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }).format(parsed);
}

function renderFactChecks(factChecks) {
  const card = els.factChecks;
  try {
    if (!card) throw new Error('fact-check container is missing');
    card.replaceChildren();
    if (!factChecks || !Array.isArray(factChecks.results) && !factChecks.reason) {
      card.hidden = true;
      return;
    }
    card.hidden = false;
    const heading = document.createElement('h3');
    heading.id = 'fact-checks-title';
    heading.textContent = 'Existing fact-check evidence';
    card.append(heading);
    const results = Array.isArray(factChecks.results) ? factChecks.results.slice(0, 3) : [];
    if (!results.length) {
      const empty = document.createElement('p');
      empty.className = 'fact-check-empty';
      empty.textContent = factCheckReason(factChecks.reason);
      card.append(empty);
    } else {
      const list = document.createElement('div');
      list.className = 'fact-check-list';
      results.forEach((item) => {
        const entry = document.createElement('article');
        entry.className = 'fact-check-entry case-card';
        const publisher = document.createElement('strong');
        publisher.textContent = item.relevance === 'weak'
          ? 'Related fact-check (different claim)'
          : (item.publisher || 'Unknown publisher');
        if (item.relevance === 'weak') {
          const source = document.createElement('span');
          source.textContent = ` — ${item.publisher || 'Unknown publisher'}`;
          publisher.append(source);
        }
        const claim = document.createElement('p');
        claim.className = 'fact-check-claim';
        claim.textContent = item.claim_text || 'Matched claim text unavailable';
        const ratingText = String(item.textual_rating || '').trim();
        const rating = document.createElement('p');
        rating.className = 'fact-check-rating';
        rating.title = ratingText || 'Rating unavailable';
        rating.textContent = `Rating: ${ratingText || 'Rating unavailable'}`;
        const matched = document.createElement('p');
        matched.className = 'fact-check-matched';
        const terms = Array.isArray(item.matched_terms) ? item.matched_terms : [];
        matched.textContent = `Matched on: ${terms.join(', ') || 'no terms reported'}`;
        const meta = document.createElement('div');
        meta.className = 'fact-check-meta';
        if (item.review_url && /^https?:\/\//i.test(String(item.review_url))) {
          const link = document.createElement('a');
          link.href = item.review_url;
          link.textContent = 'Read the fact-check';
          link.target = '_blank';
          link.rel = 'noopener noreferrer';
          meta.append(link);
        }
        const date = document.createElement('span');
        date.textContent = formatReviewDate(item.review_date);
        meta.append(date);
        entry.append(publisher, claim, rating, matched, meta);
        if (ratingText) {
          const stamp = document.createElement('span');
          stamp.className = `rating-stamp ${ratingTone(ratingText)}`;
          stamp.textContent = shortRatingLabel(ratingText);
          entry.append(stamp);
        }
        list.append(entry);
      });
      card.append(list);
    }
    if (results.length) {
      const note = document.createElement('p');
      note.className = 'fact-check-note';
      note.textContent = factChecks.match_note || 'These are existing fact-checks of similar claims, not a verification of your text.';
      card.append(note);
    }
  } catch (error) {
    try {
      const fallback = document.createElement('p');
      fallback.className = 'fact-check-empty';
      fallback.textContent = 'Fact-check results could not be displayed';
      if (card) {
        try {
          card.replaceChildren(fallback);
          card.hidden = false;
        } catch {
          if (els.results) els.results.prepend(fallback);
        }
      } else if (els.results) {
        els.results.prepend(fallback);
      }
    } catch {
      // Evidence rendering is non-critical; preserve the classifier result.
    }
    console.warn('Fact-check evidence rendering failed', error);
  }
}

function setBusy(busy, mode) {
  state.busy = busy;
  els.btnEnsemble.disabled = busy;
  els.btnDeep.disabled = busy || els.btnDeep.dataset.available === 'false';
  els.heroSampleFake.disabled = busy;
  els.heroSampleReal.disabled = busy;
  els.loader.hidden = !busy;
  if (busy) {
    els.results.hidden = true;
    els.loaderText.textContent = mode === 'deep' ? 'Running deep analysis…' : 'Running 5-model ensemble…';
    (mode === 'deep' ? els.btnDeep : els.btnEnsemble).classList.add('is-loading');
  } else {
    els.btnDeep.classList.remove('is-loading');
    els.btnEnsemble.classList.remove('is-loading');
  }
}

function setDeepAvailability(available) {
  els.btnDeep.dataset.available = available ? 'true' : 'false';
  els.btnDeep.disabled = !available;
  els.btnDeep.hidden = !available;
  els.deepStatus.hidden = true;
}

function showError(msg) {
  els.results.hidden = true;
  els.errorMsg.textContent = msg;
  els.errorBox.hidden = false;
}
function hideError() { els.errorBox.hidden = true; }

// ── Persistence: aggregate stats only; history is session-only ───────────────
function recordAnalysis(r) {
  state.stats.total += 1;
  state.stats.abstained = state.stats.abstained || 0;
  if (r.styleScoreReliable === false) {
    state.stats.abstained += 1;
  } else {
    state.stats[r.isFake ? 'fake' : 'real'] += 1;
    state.stats.confidenceSum += r.confidence;
  }
  saveJSON(STORAGE.stats, state.stats);

  if (r.styleScoreReliable !== false) state.history.unshift({
    ts: new Date().toISOString(),
    mode: r.mode,
    isFake: r.isFake,
    label: r.label,
    confidence: r.confidence,
  });
  state.history = state.history.slice(0, HISTORY_LIMIT);

  renderStats();
  renderCharts();
  renderHistory();
}

function clearHistory() {
  state.history = [];
  state.stats = { total: 0, fake: 0, real: 0, abstained: 0, confidenceSum: 0 };
  localStorage.removeItem(STORAGE.history);
  saveJSON(STORAGE.stats, state.stats);
  renderStats();
  renderCharts();
  renderHistory();
}

function renderStats() {
  const { total, fake, real, abstained = 0 } = state.stats;
  els.statTotal.textContent = total.toLocaleString();
  els.statFake.textContent = fake.toLocaleString();
  els.statReal.textContent = real.toLocaleString();
  els.statAbstained.textContent = abstained.toLocaleString();
}

// ── Charts (pure CSS / vanilla JS) ───────────────────────────────────────────
function renderCharts() {
  // Donut — conic-gradient driven by --fake percentage
  const { fake, real } = state.stats;
  const total = fake + real;
  els.legendFake.textContent = fake;
  els.legendReal.textContent = real;
  els.donutTotal.textContent = `${total} classified ${total === 1 ? 'analysis' : 'analyses'}`;
  if (!total) {
    els.donut.classList.add('empty');
    els.donut.style.setProperty('--fake', 0);
    els.donutValue.textContent = '—';
    els.donutCaption.textContent = 'no data';
  } else {
    const fakePct = (fake / total) * 100;
    els.donut.classList.remove('empty');
    els.donut.style.setProperty('--fake', fakePct.toFixed(2));
    els.donutValue.textContent = `${Math.round(fakePct)}%`;
    els.donutCaption.textContent = 'flagged fake';
  }

  // Bar chart — last 10 confidence scores, oldest → newest
  const items = [...state.history].reverse();
  if (!items.length) {
    els.barChartBars.innerHTML = '<div class="bar-chart-empty">Run an analysis to see confidence history.</div>';
    return;
  }
  els.barChartBars.innerHTML = items.map((h, i) => `
    <div class="bar ${h.isFake ? 'fake' : 'real'}" data-value="${fmtPct(h.confidence)}" data-height="${h.confidence}"
         style="--delay:${i * 0.06}s" title="${escapeHtml(h.label)} — ${fmtPct(h.confidence)} • ${fmtTime(h.ts)}"></div>`).join('');
  requestAnimationFrame(() => {
    els.barChartBars.querySelectorAll('.bar').forEach((el) => { el.style.height = `${el.dataset.height}%`; });
  });
}

// ── History list ─────────────────────────────────────────────────────────────
function renderHistory() {
  if (!state.history.length) {
    els.historyList.innerHTML = '<li class="history-empty">No analyses yet — paste an article above to get started.</li>';
    return;
  }
  els.historyList.innerHTML = state.history.map((h, i) => `
    <li class="history-item" style="--delay:${i * 0.05}s">
      <span class="badge ${h.isFake ? 'fake' : 'real'}">${escapeHtml(h.label)}</span>
      <span class="history-snippet" title="Article analyzed in this session">
        Article analyzed in this session
        <small>${h.mode === 'deep' ? 'Deep analysis' : 'Ensemble'}</small>
      </span>
      <span class="history-conf">${fmtPct(h.confidence)}</span>
      <time class="history-time" datetime="${h.ts}">${fmtTime(h.ts)}</time>
    </li>`).join('');
}

// ── Particles background ─────────────────────────────────────────────────────
function initParticles() {
  const canvas = $('particles');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (reduced || !ctx) return;
  const desktopPointer = window.matchMedia('(hover: hover) and (pointer: fine)').matches;
  let W = 0, H = 0, nodes = [], packets = [], animationFrame = 0, lastPacketAt = 0;
  let pointer = null;
  const COUNT = window.matchMedia('(max-width: 600px)').matches ? 30 : 90;
  const COLORS = ['168,85,247', '168,85,247', '168,85,247', '124,58,237'];

  function resize() {
    W = canvas.width = window.innerWidth;
    H = canvas.height = window.innerHeight;
  }
  function spawn(index) {
    return {
      x: Math.random() * W, y: Math.random() * H,
      vx: (Math.random() - 0.5) * 0.35, vy: (Math.random() - 0.5) * 0.35,
      r: Math.random() * 1.6 + 0.7, a: Math.random() * 0.35 + 0.25,
      c: COLORS[Math.floor(Math.random() * COLORS.length)], pulse: index < 6,
      phase: Math.random() * Math.PI * 2,
    };
  }
  function frame(now) {
    if (document.hidden) {
      animationFrame = 0;
      return;
    }
    ctx.clearRect(0, 0, W, H);
    const pairs = [];
    for (let i = 0; i < nodes.length; i++) {
      const p = nodes[i];
      p.x += p.vx; p.y += p.vy;
      if (p.x < -10 || p.x > W + 10 || p.y < -10 || p.y > H + 10) nodes[i] = spawn(i);
      if (desktopPointer && pointer) {
        const dx = p.x - pointer.x, dy = p.y - pointer.y, distance = Math.hypot(dx, dy);
        if (distance > 0 && distance < 120) {
          const force = (120 - distance) / 1200;
          p.x += (dx / distance) * force;
          p.y += (dy / distance) * force;
        }
      }
      for (let j = i + 1; j < nodes.length; j++) {
        const q = nodes[j];
        const dx = p.x - q.x, dy = p.y - q.y;
        const d = dx * dx + dy * dy;
        if (d < 150 * 150) {
          pairs.push([p, q]);
          ctx.beginPath();
          ctx.moveTo(p.x, p.y); ctx.lineTo(q.x, q.y);
          ctx.strokeStyle = `rgba(${p.c},${0.25 * (1 - Math.sqrt(d) / 150)})`;
          ctx.lineWidth = 0.6;
          ctx.stroke();
        }
      }
      ctx.beginPath();
      const pulse = p.pulse ? Math.sin(now / 700 + p.phase) * 0.35 + 1 : 1;
      if (p.pulse) {
        const glow = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, 16 * pulse);
        glow.addColorStop(0, `rgba(${p.c},.28)`);
        glow.addColorStop(1, `rgba(${p.c},0)`);
        ctx.fillStyle = glow;
        ctx.beginPath(); ctx.arc(p.x, p.y, 16 * pulse, 0, Math.PI * 2); ctx.fill();
      }
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r * pulse, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(${p.c},${p.a})`;
      ctx.fill();
    }
    if (now - lastPacketAt > 1500 && pairs.length) {
      const [a, b] = pairs[Math.floor(Math.random() * pairs.length)];
      packets.push({ a, b, progress: 0 });
      lastPacketAt = now;
    }
    packets = packets.filter((packet) => {
      packet.progress += .018;
      const x = packet.a.x + (packet.b.x - packet.a.x) * packet.progress;
      const y = packet.a.y + (packet.b.y - packet.a.y) * packet.progress;
      ctx.beginPath(); ctx.arc(x, y, 2, 0, Math.PI * 2);
      ctx.fillStyle = 'rgba(232,121,249,.9)'; ctx.shadowBlur = 10; ctx.shadowColor = '#E879F9'; ctx.fill();
      ctx.shadowBlur = 0;
      return packet.progress < 1;
    });
    animationFrame = requestAnimationFrame(frame);
  }

  resize();
  window.addEventListener('resize', resize);
  if (desktopPointer) {
    window.addEventListener('pointermove', (event) => { pointer = { x: event.clientX, y: event.clientY }; });
    window.addEventListener('pointerleave', () => { pointer = null; });
  }
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden && !animationFrame) animationFrame = requestAnimationFrame(frame);
  });
  nodes = Array.from({ length: COUNT }, (_, index) => spawn(index));
  animationFrame = requestAnimationFrame(frame);
}

// ── Helpers ──────────────────────────────────────────────────────────────────
const activeCounters = new WeakMap();
function animateCount(el, to, duration, suffix = '', decimals = 0) {
  if (!el) return;
  const prev = activeCounters.get(el);
  if (prev) cancelAnimationFrame(prev);
  const from = parseFloat(el.textContent) || 0;
  const start = performance.now();
  const step = (now) => {
    const t = Math.min((now - start) / duration, 1);
    const ease = 1 - Math.pow(1 - t, 3);
    const val = from + (to - from) * ease;
    el.textContent = `${val.toFixed(decimals)}${suffix}`;
    if (t < 1) activeCounters.set(el, requestAnimationFrame(step));
    else activeCounters.delete(el);
  };
  activeCounters.set(el, requestAnimationFrame(step));
}

function num(v) { const n = Number(v); return Number.isFinite(n) ? Math.round(n * 100) / 100 : 0; }
function fmtPct(v) { return `${num(v).toFixed(1)}%`; }
function fmtPct2(v) {
  const n = Number(v);
  return Number.isFinite(n) ? `${n.toFixed(2)}%` : 'n/a';
}
function fmtTime(iso) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  const diff = (Date.now() - d.getTime()) / 1000;
  if (diff < 60) return 'just now';
  if (diff < 3600) return `${Math.floor(diff / 60)} min ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)} h ago`;
  return d.toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
}
function escapeHtml(str) {
  return String(str ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
