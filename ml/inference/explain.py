"""Faithful explanations for linear models: per-feature additive contributions.

For a linear model the decision score is exactly
    score(x) = intercept + sum_i x_i * w_i
so each term x_i * w_i is the real contribution of feature i (no approximation).
Positive contributions push towards "phishing", negative towards "legitimate".
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
from sklearn.naive_bayes import ComplementNB, MultinomialNB

from ml.preprocessing.text import (
    CURRENCY_TOKEN,
    EMAIL_RE,
    EMAIL_TOKEN,
    NUMBER_TOKEN,
    URL_TOKEN,
    find_urls,
)

STAT_TITLES = {
    "log_char_length": "Длина сообщения",
    "log_word_count": "Количество слов",
    "url_count": "Количество ссылок",
    "email_count": "Количество e-mail адресов",
    "has_shortened_url": "Сокращённая ссылка",
    "has_ip_url": "Ссылка на IP-адрес",
    "uppercase_ratio": "Доля заглавных букв",
    "exclamation_count": "Восклицательные знаки",
    "digit_ratio": "Доля цифр",
    "currency_symbol_count": "Символы валют",
}
PLACEHOLDER_TITLES = {
    URL_TOKEN.strip(): "[ссылка]",
    EMAIL_TOKEN.strip(): "[e-mail]",
    NUMBER_TOKEN.strip(): "[число]",
    CURRENCY_TOKEN.strip(): "[символ валюты]",
}
_NUMBER_SPAN_RE = re.compile(r"\d+(?:[.,]\d+)*")
_CURRENCY_SPAN_RE = re.compile(r"[$£€₽¥₸]")


@dataclass
class Contribution:
    feature: str  # raw feature name, e.g. "word:verify your"
    block: str  # "word" | "char" | "stat"
    label: str  # human readable
    value: float  # feature value (TF-IDF weight or scaled statistic)
    contribution: float  # value * weight, in decision-score units


def linear_parameters(classifier) -> tuple[np.ndarray, float] | None:
    """Return (weights, intercept) such that score = intercept + X @ weights, or None."""
    if isinstance(classifier, ComplementNB):
        flp = classifier.feature_log_prob_
        return flp[1] - flp[0], 0.0
    if isinstance(classifier, MultinomialNB):
        flp, prior = classifier.feature_log_prob_, classifier.class_log_prior_
        return flp[1] - flp[0], float(prior[1] - prior[0])
    if hasattr(classifier, "coef_"):
        return np.asarray(classifier.coef_).ravel(), float(np.ravel(classifier.intercept_)[0])
    return None


def humanize(feature: str) -> tuple[str, str]:
    block, _, name = feature.partition(":")
    if block == "stat":
        return block, STAT_TITLES.get(name, name)
    words = [PLACEHOLDER_TITLES.get(tok, tok) for tok in name.split(" ")]
    text = " ".join(words)
    if block == "char":
        fragment = name.strip()
        for token, title in PLACEHOLDER_TITLES.items():
            if len(fragment) >= 3 and fragment in token:
                return block, f"«{name}» — часть метки {title}"
        return block, f"«{name}» (фрагмент символов)"
    return block, text


def contributions_for_row(row, weights: np.ndarray, names: np.ndarray) -> list[Contribution]:
    """Contributions of the non-zero features of a single CSR row."""
    row = row.tocsr()
    result = []
    for idx, value in zip(row.indices, row.data, strict=True):
        contribution = float(value * weights[idx])
        if contribution == 0.0:
            continue
        block, label = humanize(str(names[idx]))
        result.append(Contribution(str(names[idx]), block, label, float(value), contribution))
    return result


def token_spans(cleaned_text: str, feature: str) -> list[tuple[int, int]]:
    """Locate a word/bigram feature (possibly a placeholder) in the cleaned original text."""
    block, _, name = feature.partition(":")
    if block != "word":
        return []
    tokens = name.split(" ")
    if len(tokens) == 1 and tokens[0] in PLACEHOLDER_TITLES:
        token = tokens[0]
        if token == URL_TOKEN.strip():
            return [(s.start, s.end) for s in find_urls(cleaned_text)]
        if token == EMAIL_TOKEN.strip():
            return [m.span() for m in EMAIL_RE.finditer(cleaned_text)]
        if token == NUMBER_TOKEN.strip():
            return [m.span() for m in _NUMBER_SPAN_RE.finditer(cleaned_text)]
        return [m.span() for m in _CURRENCY_SPAN_RE.finditer(cleaned_text)]
    if any(tok in PLACEHOLDER_TITLES for tok in tokens):
        return []
    pattern = r"\b" + r"\W+".join(re.escape(tok) for tok in tokens) + r"\b"
    return [m.span() for m in re.finditer(pattern, cleaned_text, re.IGNORECASE)][:20]
