"""Classification metrics, score extraction and risk threshold selection."""

from __future__ import annotations

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)


def raw_scores(model, X) -> np.ndarray:  # noqa: N803
    """Continuous score for ranking metrics (decision function or P(class 1))."""
    if hasattr(model, "decision_function"):
        return np.asarray(model.decision_function(X), dtype=float)
    return np.asarray(model.predict_proba(X)[:, 1], dtype=float)


def binary_metrics(y_true, y_pred, scores, probabilities=None) -> dict:
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    result = {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_true, scores)),
        "pr_auc": float(average_precision_score(y_true, scores)),
        "false_positive_rate": float(fp / (fp + tn)) if (fp + tn) else 0.0,
        "false_negative_rate": float(fn / (fn + tp)) if (fn + tp) else 0.0,
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        "support": {"legitimate": int(tn + fp), "phishing": int(fn + tp)},
    }
    if probabilities is not None:
        result["brier_score"] = float(brier_score_loss(y_true, probabilities))
    return result


def f1_optimal_threshold(y_true, probabilities) -> float:
    precision, recall, thresholds = precision_recall_curve(y_true, probabilities)
    f1 = 2 * precision * recall / np.clip(precision + recall, 1e-12, None)
    best = int(np.argmax(f1[:-1]))  # last PR point has no threshold
    return float(thresholds[best])


def select_risk_thresholds(
    y_true, probabilities, *, target_recall: float = 0.995, target_precision: float = 0.995
) -> dict:
    """Pick risk thresholds on validation data.

    - ``decision``: F1-optimal threshold -> predicted class "phishing" if p >= decision.
    - ``low``: highest threshold that still keeps recall >= target_recall, i.e. messages
      scored below it are "low risk" and contain at most (1-target_recall) of phishing.
    - ``high``: lowest threshold whose precision >= target_precision.
    Thresholds are ordered low <= decision <= high; the band between low and high is the
    "medium" (uncertain) zone.
    """
    y_true = np.asarray(y_true)
    probabilities = np.asarray(probabilities)
    precision, recall, thresholds = precision_recall_curve(y_true, probabilities)
    precision, recall = precision[:-1], recall[:-1]
    decision = f1_optimal_threshold(y_true, probabilities)

    keeps_recall = thresholds[recall >= target_recall]
    low = float(keeps_recall.max()) if keeps_recall.size else float(thresholds.min())
    precise = thresholds[precision >= target_precision]
    high = float(precise.min()) if precise.size else float(thresholds.max())

    low = min(low, decision)
    high = max(high, decision)
    return {
        "low": low,
        "decision": decision,
        "high": high,
        "target_recall_for_low": target_recall,
        "target_precision_for_high": target_precision,
    }


def risk_level(probability: float, thresholds: dict) -> str:
    if probability >= thresholds["high"]:
        return "high"
    if probability >= thresholds["low"]:
        return "medium"
    return "low"
