"""Hand-crafted numeric message features (length, punctuation, capitals, URLs)."""

from __future__ import annotations

import math

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin

from ml.features.urls import analyze_url
from ml.preprocessing.text import basic_clean, find_emails, find_urls

STAT_FEATURE_NAMES = (
    "log_char_length",
    "log_word_count",
    "url_count",
    "email_count",
    "has_shortened_url",
    "has_ip_url",
    "uppercase_ratio",
    "exclamation_count",
    "digit_ratio",
    "currency_symbol_count",
)
_CURRENCY = set("$£€₽¥₸")


def message_stats(raw_text: str) -> list[float]:
    text = basic_clean(raw_text)
    letters = [ch for ch in text if ch.isalpha()]
    upper = sum(1 for ch in letters if ch.isupper())
    digits = sum(1 for ch in text if ch.isdigit())
    urls = [analyze_url(span.text) for span in find_urls(text)]
    length = max(len(text), 1)
    return [
        math.log1p(len(text)),
        math.log1p(len(text.split())),
        float(min(len(urls), 10)),
        float(min(len(find_emails(text)), 10)),
        float(any(u.is_shortener for u in urls)),
        float(any(u.is_ip_address for u in urls)),
        upper / len(letters) if letters else 0.0,
        float(min(text.count("!"), 10)),
        digits / length,
        float(min(sum(1 for ch in text if ch in _CURRENCY), 10)),
    ]


class TextStatsTransformer(TransformerMixin, BaseEstimator):
    """Stateless transformer: list of raw texts -> dense matrix of STAT_FEATURE_NAMES."""

    def fit(self, X, y=None):  # noqa: N803 (sklearn convention)
        return self

    def transform(self, X):  # noqa: N803
        return np.asarray([message_stats(str(t)) for t in X], dtype=np.float64)

    def get_feature_names_out(self, input_features=None):
        return np.asarray([f"stat:{name}" for name in STAT_FEATURE_NAMES], dtype=object)
