import numpy as np

from ml.evaluation.metrics import binary_metrics, risk_level, select_risk_thresholds


def test_binary_metrics_confusion_matrix():
    m = binary_metrics([0, 0, 1, 1], [0, 1, 1, 1], [0.1, 0.6, 0.7, 0.9])
    assert m["confusion_matrix"] == {"tn": 1, "fp": 1, "fn": 0, "tp": 2}
    assert m["recall"] == 1.0
    assert abs(m["precision"] - 2 / 3) < 1e-9


def test_thresholds_are_ordered_and_risk_levels():
    rng = np.random.default_rng(0)
    y = np.r_[np.zeros(500), np.ones(100)]
    p = np.clip(np.r_[rng.beta(1, 6, 500), rng.beta(6, 1, 100)], 0, 1)
    t = select_risk_thresholds(y, p)
    assert t["low"] <= t["decision"] <= t["high"]
    assert risk_level(0.0, t) == "low"
    assert risk_level(1.0, t) == "high"
    assert risk_level(t["low"], t) in {"medium", "high"}
