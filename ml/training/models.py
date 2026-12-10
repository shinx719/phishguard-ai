"""Candidate classifiers and their hyper-parameter grids."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import ComplementNB, MultinomialNB
from sklearn.svm import LinearSVC

RANDOM_STATE = 42


@dataclass(frozen=True)
class ModelSpec:
    key: str
    title: str
    factory: Callable[..., object]
    grid: list[dict] = field(default_factory=list)
    # Naive Bayes has no class_weight: imbalance is handled with balanced sample weights.
    needs_sample_weight: bool = False
    linear: bool = True  # whether per-feature additive contributions are available


MODEL_SPECS: tuple[ModelSpec, ...] = (
    ModelSpec(
        "multinomial_nb",
        "Multinomial Naive Bayes",
        lambda **p: MultinomialNB(**p),
        [{"alpha": a} for a in (0.01, 0.03, 0.1, 0.3, 1.0)],
        needs_sample_weight=True,
    ),
    ModelSpec(
        "complement_nb",
        "Complement Naive Bayes",
        lambda **p: ComplementNB(**p),
        [{"alpha": a} for a in (0.01, 0.03, 0.1, 0.3, 1.0)],
        needs_sample_weight=True,
    ),
    ModelSpec(
        "logistic_regression",
        "Logistic Regression",
        # scikit-learn >= 1.10 parameterises regularisation by alpha = 1 / C.
        lambda **p: LogisticRegression(
            class_weight="balanced", max_iter=5000, random_state=RANDOM_STATE, **p
        ),
        [{"alpha": a} for a in (1.0, 0.25, 1 / 16, 1 / 64)],
    ),
    ModelSpec(
        "linear_svm",
        "Linear SVM (LinearSVC)",
        lambda **p: LinearSVC(class_weight="balanced", random_state=RANDOM_STATE, **p),
        [{"C": c} for c in (0.1, 0.3, 1.0, 3.0)],
    ),
    ModelSpec(
        "random_forest",
        "Random Forest",
        lambda **p: RandomForestClassifier(
            n_estimators=300,
            max_features="sqrt",
            class_weight="balanced_subsample",
            n_jobs=-1,
            random_state=RANDOM_STATE,
            **p,
        ),
        [{"min_samples_leaf": 1}, {"min_samples_leaf": 2}],
        linear=False,
    ),
)

SPECS_BY_KEY = {spec.key: spec for spec in MODEL_SPECS}
