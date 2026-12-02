import numpy as np

from experiments.phase_c.eval_harness import bootstrap_ci, prediction_metrics


def test_bootstrap_ci_is_reproducible_on_synthetic_predictions():
    truth = np.array([0, 0, 1, 1])
    predictions = np.array([0, 1, 1, 0])
    probabilities = np.array([0.2, 0.7, 0.8, 0.3])

    first = bootstrap_ci(truth, predictions, probabilities, "balanced_accuracy", resamples=20)
    second = bootstrap_ci(truth, predictions, probabilities, "balanced_accuracy", resamples=20)

    assert first == second
    assert first is not None
    assert len(first) == 2


def test_prediction_metrics_uses_real_probability_threshold():
    truth = np.array([0, 0, 1, 1])
    probabilities = np.array([0.2, 0.8, 0.7, 0.9])

    metrics = prediction_metrics(truth, probabilities, threshold=0.5)

    assert metrics["decision_threshold"] == 0.5
    assert metrics["confusion_matrix"] == [[1, 1], [0, 2]]
    assert metrics["per_class_recall"]["false_claim"] == 0.5
