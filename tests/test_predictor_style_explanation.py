from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from scipy.sparse import csr_matrix

from predictor import FakeNewsPredictor


def test_style_explanation_matches_dense_fixture_computation():
    vectorizer = SimpleNamespace(
        transform=lambda texts: csr_matrix([[2.0, 1.0, 1.0, 0.0]]),
        get_feature_names_out=lambda: np.array(["alpha", "beta", "gamma", "delta"]),
    )
    coefficient = np.array([[-2.0, 3.0, -1.0, 4.0]])
    model = SimpleNamespace(
        calibrated_classifiers_=[SimpleNamespace(estimator=SimpleNamespace(coef_=coefficient))]
    )
    predictor = FakeNewsPredictor()
    predictor.loaded = True
    predictor.vectorizer = vectorizer
    predictor.models = {"lr": model}

    with patch("predictor.preprocess", return_value="alpha gamma"):
        actual = predictor.explain_style("", "alpha gamma")

    dense_row = vectorizer.transform(["alpha gamma"]).toarray()[0]
    dense_contributions = dense_row * coefficient[0]
    total = np.abs(dense_contributions[dense_contributions != 0]).sum()
    expected = {
        "fake": [
            {"term": "alpha", "direction": "fake", "relative_weight": round(4.0 / total, 6)},
            {"term": "gamma", "direction": "fake", "relative_weight": round(1.0 / total, 6)},
        ],
        "real": [
            {"term": "beta", "direction": "real", "relative_weight": round(3.0 / total, 6)},
        ],
    }
    assert actual == expected
