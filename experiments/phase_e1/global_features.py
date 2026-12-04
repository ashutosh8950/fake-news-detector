"""Report global Logistic Regression TF-IDF features without reading article text."""

import re
from pathlib import Path

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "models" / "calibrated"
OUTPUT = ROOT / "experiments" / "phase_e1" / "RESULTS.md"
ARTIFACT_MARKERS = (
    "reuters",
    "associated press",
    "ap news",
    "getty",
    "pic twitter",
    "twitter com",
    "com",
    "watch",
    "read",
    "video",
    "feature",
    "photo",
    "screenshot",
    "via",
    "image",
    "featured",
    "read more",
    "dateline",
    "washington",
    "london",
    "beijing",
    "moscow",
    "new york",
    "paris",
    "berlin",
    "tokyo",
    "kabul",
    "baghdad",
    "jerusalem",
    "brussels",
    "seoul",
    "canberra",
)


def is_artifact(feature: str) -> bool:
    normalized = feature.casefold()
    return any(re.search(rf"\b{re.escape(marker)}\b", normalized) for marker in ARTIFACT_MARKERS)


def coefficients(model: object) -> np.ndarray:
    estimators = getattr(model, "calibrated_classifiers_", [])
    folds = [
        calibrated.estimator.coef_[0]
        for calibrated in estimators
        if hasattr(getattr(calibrated, "estimator", None), "coef_")
    ]
    if folds:
        return np.mean(np.asarray(folds), axis=0)
    return np.asarray(model.coef_[0])


def render_rows(features: np.ndarray, weights: np.ndarray) -> str:
    lines = []
    for feature, weight in zip(features, weights):
        flag = "artifact candidate" if is_artifact(str(feature)) else "content/unclear"
        lines.append(f"| `{feature}` | `{weight:.6f}` | {flag} |")
    return "\n".join(lines)


def main() -> None:
    vectorizer = joblib.load(MODELS / "vectorizer.pkl")
    model = joblib.load(MODELS / "lr_calibrated.pkl")
    feature_names = vectorizer.get_feature_names_out()
    weights = coefficients(model)
    fake_indices = np.argsort(weights)[:25]
    real_indices = np.argsort(weights)[-25:][::-1]

    fake_features = feature_names[fake_indices]
    real_features = feature_names[real_indices]
    fake_weights = weights[fake_indices]
    real_weights = weights[real_indices]
    fake_artifacts = sum(is_artifact(str(feature)) for feature in fake_features)
    real_artifacts = sum(is_artifact(str(feature)) for feature in real_features)

    print(f"Top 25 global features toward fake (artifact candidates: {fake_artifacts}/25)")
    for feature, weight in zip(fake_features, fake_weights):
        print(f"{feature}\t{weight:.6f}\t{'artifact candidate' if is_artifact(str(feature)) else 'content/unclear'}")
    print(f"Top 25 global features toward real (artifact candidates: {real_artifacts}/25)")
    for feature, weight in zip(real_features, real_weights):
        print(f"{feature}\t{weight:.6f}\t{'artifact candidate' if is_artifact(str(feature)) else 'content/unclear'}")

    OUTPUT.write_text(
        "# E1 global style features\n\n"
        "These are global Logistic Regression coefficient features, not text excerpts. "
        "Negative coefficients push toward the production fake class (0); positive coefficients push toward the real class (1). "
        "Artifact flags are heuristic review flags, not proof of causation.\n\n"
        "## Toward fake\n\n"
        "| feature | coefficient | review flag |\n|---|---:|---|\n"
        + render_rows(fake_features, fake_weights)
        + f"\n\nArtifact candidates: **{fake_artifacts}/25**.\n"
        + "\n\n## Toward real\n\n"
        "| feature | coefficient | review flag |\n|---|---:|---|\n"
        + render_rows(real_features, real_weights)
        + f"\n\nArtifact candidates: **{real_artifacts}/25**.\n"
        + "\n\n## Finding\n\n"
        "`reuters` and `washington reuters` are among the strongest real-direction features. Many fake-direction features are web-page leftovers, including image credits, embedded-tweet text, and `watch`/`read` prompts. "
        "This is consistent with the shortcut-learning result documented in `experiments/phase_c/RESULTS.md`. These features explain the style score only; they do not establish truth.\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
