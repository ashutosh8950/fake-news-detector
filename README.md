# Fake News Detector

![Python 3.11](https://img.shields.io/badge/Python-3.11-blue.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.111.0-009688.svg?logo=fastapi)
![spaCy](https://img.shields.io/badge/spaCy-NLP-09A3D5.svg)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)
![CI/CD](https://github.com/ashutosh8950/fake-news-detector/actions/workflows/ci.yml/badge.svg)

## Dashboard Preview
![TruthScan Dashboard](assets/dashboard-preview.png)

An ultra-fast Fake News Detection API leveraging a calibrated Machine Learning ensemble and spaCy NLP preprocessing. It scores writing-style similarity to an ISOT-style news dataset; outside that distribution, the style score is close to chance and is not a fact-check. See the [model card](docs/MODEL_CARD.md) for the evidence, intended use, and limitations.

**Honest headline:** grouped in-domain accuracy is **96.39%** on 3,653 held-out rows. On the small Indian pilot, balanced accuracy is **48.68%**, near chance outside ISOT. The **98.44%** result is the original random-split result and is **not comparable** to the grouped evaluation.

### What this measures

The 96.39% grouped score measures performance on this dataset's source, time, topic, and writing-style mixture after duplicate groups are separated. It does not measure fact-checking ability, publisher-held-out generalization, time-held-out generalization, or real-world accuracy. Phase B found measurable publisher/format and topic shortcuts, so external performance must be evaluated separately.

---

## Features

| Feature | Description |
|---------|-------------|
| **5 ML Model Ensemble** | Combines Logistic Regression, Decision Tree, Gradient Boosting, Naive Bayes, and Linear SVC for average calibrated probability-based prediction. |
| **spaCy NLP Pipeline** | Fast, production-ready natural language processing (`en_core_web_sm`). |
| **Rate Limiting** | Protected with SlowAPI — 10 requests/minute per IP on analysis endpoint. |
| **Input Validation** | Strict length and whitespace sanitization using Pydantic V2 validators. |
| **Structured Logging** | Clean, asynchronous, and rotating logs using Loguru. |
| **CI/CD** | Automated testing via GitHub Actions. |
| **Docker Support** | Fully containerized for easy scaling and deployment. |
| **REST API** | 5 specialized endpoints for health checks, model metadata, metrics, and text analysis. |
| **Live deployment on Render** | Fully hosted and accessible online. |
| **DistilBERT Deep Analysis** | Optional external model; the reported 99.97% accuracy is not reproducible from this repository. |

---

## Tech Stack

- **Backend Framework**: FastAPI (with Uvicorn & Gunicorn)
- **Machine Learning**: scikit-learn
- **NLP Preprocessing**: spaCy (`en_core_web_sm`)
- **Data Handling**: pandas, numpy
- **Rate Limiting**: slowapi
- **Validation**: Pydantic Settings
- **Testing**: pytest, httpx
- **Logging**: Loguru
- **Transformer Model**: HuggingFace DistilBERT (fine-tuned)
- **Model Hub**: Hugging Face — GuptaAshutosh/truthscan-fake-news-distilbert

---

## Project Structure

```text
.
├── .github/
│   └── workflows/
│       └── ci.yml
├── data/
│   ├── Fake.csv
│   └── True.csv
├── frontend/
│   ├── app.js
│   ├── index.html
│   └── style.css
├── models/
│   └── calibrated/
│       ├── dt_calibrated.pkl
│       ├── gbc_calibrated.pkl
│       ├── lr_calibrated.pkl
│       ├── nb_calibrated.pkl
│       ├── svc_calibrated.pkl
│       └── vectorizer.pkl
├── routers/
│   └── api.py
├── tests/
│   ├── __init__.py
│   ├── test_api.py
│   └── test_nasa.py
├── .dockerignore
├── .env
├── .gitignore
├── app.py
├── config.py
├── distilbert_predictor.py
├── Dockerfile
├── download_data.py
├── download_models.py
├── predictor.py
├── preprocessor.py
├── README.md
├── render.yaml
├── requirements.txt
├── train_production.py
└── legacy/train_legacy.py
```

---

## Local Setup

**1. Clone repo**
```bash
git clone https://github.com/ashutosh8950/fake-news-detector.git
cd fake-news-detector
```

**2. Install dependencies**
```bash
pip install -r requirements.txt
```

**3. Download spaCy model**
```bash
python -m spacy download en_core_web_sm
```

**4. Prepare the calibrated production artifacts**

Download the model artifacts required by the application:

```bash
python download_models.py
```

This downloads the five calibrated classifiers, TF-IDF vectorizer, and trusted `artifact_manifest.json` into `models/calibrated/`, along with `evaluation_results/phase2_calibration_report.json`.

To regenerate these artifacts locally instead, provide the expected dataset files `data/Fake.csv` and `data/True.csv`, then run:

```bash
python train_production.py
```

The canonical command consumes the duplicate-aware split manifest, fits TF-IDF on training rows only, calibrates the five production models, writes predictions and metrics, and generates the trusted manifest. The old six-model workflow is retained only as `legacy/train_legacy.py` and is not a production rebuild.

**5. Run the server**

```bash
python app.py
```

The application can start without model artifacts so that `/health`, `/docs`, and the frontend remain available for diagnosis. In that state `/health` returns HTTP 503 with `status: "not_ready"` and `models_loaded: false`, while `/analyze` returns HTTP 503 with `Inference unavailable: trusted model artifacts are not ready.` and never fabricates a prediction. The frontend displays `API available · models unavailable`. Inference becomes ready only after the artifact bundle passes the repository's verification checks; this does not authorize use of untrusted or historically unauthenticated artifacts.

DistilBERT deep analysis is optional. The base requirements do not install Transformers or PyTorch. Even if these dependencies are installed separately, deep analysis is available only if the DistilBERT model loads successfully; otherwise, `/analyze/deep` returns HTTP 503. The standard five-model ensemble does not require DistilBERT.

---

## Docker Instructions

**1. Build image**
```bash
docker build -t fake-news-detector .
```

**2. Run container**
```bash
docker run -p 8000:8000 fake-news-detector
```

---

## Run Tests

Run the full pytest suite (no server needed):
```bash
python -m pytest -v tests/
```

The repository CI job runs the synthetic application/readiness and contract suites without downloading datasets, model artifacts, or the spaCy language model. The model-dependent held-out test requires separately provisioned, trusted artifacts and is not part of the no-artifact CI job.

---

## API Endpoints

### 1. Health Check
`GET /health`

**Response Example**
```json
{
  "status": "ok",
  "models_loaded": true,
  "uptime_seconds": 45.2
}
```

### 2. Models Info
`GET /models/info`

**Response Example**
```json
{
  "gbc": {
    "name": "Gradient Boosting",
    "accuracy": 98.5,
    "precision": 98.52,
    "recall": 98.5,
    "f1": 98.51
  },
  "lr": {
    "name": "Logistic Regression",
    "accuracy": 97.53,
    "precision": 97.53,
    "recall": 97.53,
    "f1": 97.53
  }
}
```

### 3. Analyze News
`POST /analyze`

**Request Example**
```json
{
  "title": "Local Man Discovers Infinite Energy",
  "text": "A local scientist has completely defied the laws of thermodynamics in his garage..."
}
```

**Response Example**
```json
{
  "predictions": {
    "Logistic Regression": "Fake",
    "Decision Tree": "Fake",
    "Gradient Boosting": "Fake",
    "Naive Bayes": "Fake",
    "Linear SVC": "Fake"
  },
  "ensemble_label": "Fake",
  "overall_confidence": 100.0,
  "processing_time_ms": 12.4
}
```

For style-score safety, `/analyze` counts words in the trimmed headline and
article text together. Inputs below `MIN_WORDS_FOR_STYLE_SCORE = 100` return
the raw per-model scores for transparency but abstain from a style verdict and
include `style_score_reliable: false`, `word_count`, and a note explaining why.
The threshold is a conservative engineering choice, not a tuned performance
cutoff. Set the `STYLE_MIN_WORDS` environment variable to override it.
`/analyze` still returns `ensemble_label` for short text; the UI hides that
field behind the abstention card.

### 4. Deep Analyze (DistilBERT)
`POST /analyze/deep`

### Fact-check lookup (optional)

Deep analysis and opt-in standard analysis can include fact-check results. Set
`include_fact_checks: true` in the `/analyze` request to extract up to three
claim-like sentences and send those sentences to Google's Fact Check Tools API.
The response contains the publisher, original rating, URL, and date without
inventing or paraphrasing a verdict. Without the key, the result is an empty
object with reason `no_api_key`. Empty results use explicit reason codes:
`no_matches`, `no_relevant_matches`, `no_claims`, `no_api_key`, `timeout`,
`http_<status>`, `parse_error`, or `error`. Successful lookups return
`results` cards.

Successful results include a `match_note` explaining that they are existing
fact-checks of similar claims, not a verification of the submitted text. The
lookup preserves Google's full free-text rating (truncated to 200 characters)
and only returns the first five ranked matches. `query_used` identifies the
query that produced the matches, while `queries_tried` records the progressive
broadening sequence sent to Google.

Fact-checking is best-effort and has a bounded total budget. Timeouts and
other lookup errors return the normal model analysis with an empty result and a
reason such as `timeout` or `error`; they never fail `/analyze`.

This is a lookup service, not a fact-checker: it only finds existing published
reviews and does not verify new claims. The API key environment variable is
`FACTCHECK_API_KEY`.
Rate limit: 5 requests/minute

**Request Example**
```json
{
  "title": "Local Man Discovers Infinite Energy",
  "text": "A local scientist has completely defied the laws of thermodynamics..."
}
```

**Response Example**
```json
{
  "label": "FAKE",
  "confidence": 97.9,
  "processing_time_ms": 245.3
}
```

### 5. Metrics
`GET /metrics`

Returns API usage statistics and health metrics. Note: These metrics are process-local and will reset upon application restart.

**Response Example**
```json
{
  "total_requests": 150,
  "fake_detected": 85,
  "real_detected": 65,
  "avg_confidence": 94.5,
  "uptime_seconds": 3600.5,
  "models_loaded": true,
  "api_version": "2.0.0"
}
```

---

## Model Accuracy

The primary grouped evaluation reports 96.39% accuracy on 3,653 held-out articles, with Brier score 0.034900 and ECE 0.013305. This split keeps duplicate-aware groups together and is the headline release metric. The Indian pilot reports 48.68% balanced accuracy, which is near chance outside ISOT.

The original random split reported 98.44% accuracy; this result is not comparable to the grouped result because the protocols differ. The grouped protocol is more conservative because it prevents related article groups from crossing the evaluation boundary.

| Model | Original random-split accuracy |
|-------|-------------------------------:|
| **Gradient Boosting** | 98.66% |
| **Linear SVC** | 97.84% |
| **Decision Tree** | 98.66% |
| **Logistic Regression** | 97.43% |
| **Naive Bayes** | 94.96% |

These model-level numbers are from the original random split and are not
comparable to the primary grouped result. See the [evidence table](docs/EVIDENCE_TABLE.md)
and [model card](docs/MODEL_CARD.md) for the committed sources.

---

## AI Models

## Known Limitations

The style model is close to a coin flip outside ISOT. The E2 shortcut test shows that adding dateline and suffix markers can move predictions substantially, so source-style artifacts remain a material weakness. The fact-check layer only finds existing fact-checks; it does not verify claims. Its benchmark is small, and false-claim coverage is circular because those rows were collected from the same Google index.

Metrics are in-memory and reset when the server restarts. On the Render free tier, cold starts take about 50 seconds. DistilBERT results are reported externally and are not reproducible from this repository.

Classifier accuracy is measured on the training distribution's dominant topics; performance on underrepresented topics (e.g., science/space news) has not been separately validated and may be less reliable.

The production ensemble uses five models. Random Forest was removed because its calibrated artifact caused memory issues on constrained deployment environments; the five-model ensemble performs equal or better on the held-out evaluation.

- TruthScan estimates whether an article resembles patterns learned from its dataset; it does not verify claims against live external sources, and confidence is calibrated probability on the evaluation distribution, not factual certainty.

| Model | Type | Accuracy | Hosted |
|---|---|---|---|
| Ensemble (5 models) | TF-IDF + scikit-learn | 96.39% grouped / 98.44% original random split | Local |
| DistilBERT | Fine-tuned Transformer | 99.97% reported, not reproducible here | Hugging Face |

*The DistilBERT figure is externally reported and is not reproducible from this repository; its training script and evaluation artifacts are absent.*

Hugging Face Model: https://huggingface.co/GuptaAshutosh/truthscan-fake-news-distilbert

---

## Live Demo

Test the application live: [https://truthscan-fake-news-detector.onrender.com](https://truthscan-fake-news-detector.onrender.com)
