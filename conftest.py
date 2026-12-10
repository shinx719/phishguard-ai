"""Shared fixtures: a tiny model trained on synthetic toy messages (no real data needed)."""

import pytest
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator
from sklearn.linear_model import LogisticRegression

from ml.features.pipeline import FeatureConfig, build_feature_pipeline
from ml.inference.detector import save_artifacts

PHISHING = [
    "Your account is suspended, verify your password at http://bit.ly/{i} immediately",
    "Dear customer, confirm your card number at http://secure-{i}.top to avoid closure",
    "You have won a prize of ${i}000, click here to claim your reward now",
    "Urgent: unusual sign-in detected, log in here http://10.0.0.{i}/login to restore access",
]
LEGITIMATE = [
    "Hi team, the meeting {i} is moved to Thursday, agenda attached",
    "Thanks for the notes from lecture {i}, see you at the library",
    "Your order {i} has shipped and will arrive on Monday",
    "Reminder: project review number {i} tomorrow at 10 in room B",
]


def toy_corpus():
    texts, labels = [], []
    for i in range(1, 16):
        for template in PHISHING:
            texts.append(template.format(i=i))
            labels.append(1)
        for template in LEGITIMATE:
            texts.append(template.format(i=i))
            labels.append(0)
    return texts, labels


@pytest.fixture(scope="session")
def toy_model_dir(tmp_path_factory):
    texts, labels = toy_corpus()
    features = build_feature_pipeline(FeatureConfig(word_max_features=2000, char_max_features=2000))
    X = features.fit_transform(texts)  # noqa: N806
    clf = LogisticRegression(class_weight="balanced", max_iter=1000).fit(X, labels)
    calibrator = CalibratedClassifierCV(FrozenEstimator(clf), method="sigmoid").fit(X, labels)
    model_dir = tmp_path_factory.mktemp("model")
    save_artifacts(
        model_dir,
        features,
        clf,
        calibrator,
        {
            "model_version": "test",
            "model_key": "logistic_regression",
            "algorithm": "Logistic Regression",
            "thresholds": {"low": 0.2, "decision": 0.5, "high": 0.8},
        },
    )
    return model_dir
