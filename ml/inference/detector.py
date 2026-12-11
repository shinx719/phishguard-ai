"""Load the trained model artifact and analyse single messages."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import joblib
import numpy as np

from ml.evaluation.metrics import risk_level
from ml.features.indicators import DetectedIndicator, detect_indicators
from ml.features.pipeline import feature_names
from ml.inference.explain import (
    Contribution,
    contributions_for_row,
    linear_parameters,
    token_spans,
)
from ml.preprocessing.text import MAX_MODEL_CHARS, basic_clean, detect_script_language

ARTIFACT_NAME = "phishguard_model.joblib"
CARD_NAME = "model_card.json"
TOP_K = 8
LANGUAGE_NAMES = {"en": "английском", "ru": "русском"}
# Shown for Russian text until the model is evaluated on real Russian phishing messages
# (scripts/evaluate_external.py, docs/DATA_SOURCES.md, decision D-020).
RU_LIMITATION_WARNING = (
    "Русскоязычная часть модели обучена на машинном переводе английских сообщений и "
    "проверена на реальных русских легитимных сообщениях, но не на реальном русском "
    "фишинге. Служебные уведомления (заказы, коды подтверждения) она часто ошибочно считает "
    "фишингом. Оценка для русского текста экспериментальная — проверяйте сообщение вручную."
)


class ModelNotAvailableError(RuntimeError):
    """Raised when model files are missing or fail the integrity check."""


@dataclass
class HighlightedFeature:
    feature: str
    label: str
    block: str
    contribution: float
    spans: list[tuple[int, int]] = field(default_factory=list)


@dataclass
class AnalysisResult:
    is_phishing: bool
    phishing_probability: float
    risk_level: str
    decision_threshold: float
    thresholds: dict[str, float]
    language: str
    model_applicable: bool
    warnings: list[str]
    cleaned_text: str
    truncated: bool
    top_phishing_features: list[HighlightedFeature]
    top_legitimate_features: list[HighlightedFeature]
    contribution_totals: dict[str, float]
    indicators: list[DetectedIndicator]
    model_version: str

    def to_dict(self) -> dict:
        return asdict(self)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def save_artifacts(model_dir: Path, features, classifier, calibrator, card: dict) -> dict:
    """Persist the fitted objects and a model card that pins the artifact's SHA-256."""
    model_dir.mkdir(parents=True, exist_ok=True)
    artifact_path = model_dir / ARTIFACT_NAME
    joblib.dump(
        {"features": features, "classifier": classifier, "calibrator": calibrator},
        artifact_path,
        compress=3,
    )
    card = {**card, "artifact": ARTIFACT_NAME, "artifact_sha256": sha256_file(artifact_path)}
    (model_dir / CARD_NAME).write_text(
        json.dumps(card, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return card


class PhishingDetector:
    def __init__(self, artifact: dict, card: dict):
        self.features = artifact["features"]
        self.classifier = artifact["classifier"]
        self.calibrator = artifact["calibrator"]
        self.card = card
        self.thresholds = card["thresholds"]
        self.version = card["model_version"]
        self.names = feature_names(self.features)
        self.languages = list(card.get("dataset", {}).get("languages", ["en"]))
        self.applicable_languages = set(self.languages)
        if {"en", "ru"} <= self.applicable_languages:
            self.applicable_languages.add("mixed")
        self.independently_tested = set(card.get("independently_tested_languages", []))
        self.linear = linear_parameters(self.classifier)

    @classmethod
    def load(cls, model_dir: Path) -> PhishingDetector:
        """Load artifacts after verifying the SHA-256 recorded in the model card.

        joblib/pickle can execute code on load, so only an artifact whose hash matches
        the card produced by scripts/train.py is accepted.
        """
        card_path, artifact_path = model_dir / CARD_NAME, model_dir / ARTIFACT_NAME
        if not card_path.exists() or not artifact_path.exists():
            raise ModelNotAvailableError(
                f"Model files not found in {model_dir}. Run `uv run python scripts/train.py` "
                "or `uv run python scripts/download_model.py`."
            )
        card = json.loads(card_path.read_text(encoding="utf-8"))
        expected = card.get("artifact_sha256")
        if not expected or sha256_file(artifact_path) != expected:
            raise ModelNotAvailableError(
                f"Integrity check failed for {artifact_path}: SHA-256 does not match model card."
            )
        return cls(joblib.load(artifact_path), card)

    def predict_proba(self, texts: list[str]) -> np.ndarray:
        return self.calibrator.predict_proba(self.features.transform(texts))[:, 1]

    def analyze(self, text: str) -> AnalysisResult:
        if not text or not text.strip():
            raise ValueError("Empty message")
        X = self.features.transform([text])  # noqa: N806
        probability = float(self.calibrator.predict_proba(X)[0, 1])
        cleaned = basic_clean(text)
        language = detect_script_language(text)

        top_phish, top_legit, totals = [], [], {}
        known_words = sum(1 for i in X.tocsr().indices if self.names[i].startswith("word:"))
        if self.linear is not None:
            weights, intercept = self.linear
            contributions = contributions_for_row(X, weights, self.names)
            totals = {"intercept": intercept}
            for c in contributions:
                totals[c.block] = totals.get(c.block, 0.0) + c.contribution
            totals = {k: round(v, 4) for k, v in totals.items()}
            positive = sorted(
                (c for c in contributions if c.contribution > 0), key=lambda c: -c.contribution
            )[:TOP_K]
            negative = sorted(
                (c for c in contributions if c.contribution < 0), key=lambda c: c.contribution
            )[:TOP_K]
            top_phish = [self._highlight(cleaned, c) for c in positive]
            top_legit = [self._highlight(cleaned, c) for c in negative]

        warnings = []
        if language not in self.applicable_languages:
            names = [LANGUAGE_NAMES.get(x, x) for x in self.languages]
            supported = " и ".join(names) + (" языках" if len(names) > 1 else " языке")
            warnings.append(
                f"Модель обучена на сообщениях на {supported}. Для текста на другом языке "
                "оценка модели ненадёжна — ориентируйтесь на обнаруженные индикаторы."
            )
        if known_words == 0:
            warnings.append(
                "В тексте нет ни одного слова из словаря модели, поэтому её оценка почти "
                "не зависит от содержания сообщения."
            )
        # Out-of-domain input: keep the model's class and probability, but report the
        # result as uncertain (medium risk) instead of a confident low/high level.
        model_applicable = not warnings
        level = risk_level(probability, self.thresholds) if model_applicable else "medium"
        if not model_applicable:
            warnings.append(
                "Уровень риска установлен как «средний»: результат вне области применимости "
                "модели и требует ручной проверки."
            )
        elif language in ("ru", "mixed") and "ru" not in self.independently_tested:
            warnings.append(RU_LIMITATION_WARNING)
        truncated = len(text) > MAX_MODEL_CHARS
        if truncated:
            warnings.append(
                f"Модель анализирует первые {MAX_MODEL_CHARS} символов сообщения; "
                "индикаторы проверяются по всему тексту."
            )
        return AnalysisResult(
            is_phishing=probability >= self.thresholds["decision"],
            phishing_probability=probability,
            risk_level=level,
            decision_threshold=self.thresholds["decision"],
            thresholds={k: self.thresholds[k] for k in ("low", "decision", "high")},
            language=language,
            model_applicable=model_applicable,
            warnings=warnings,
            cleaned_text=cleaned,
            truncated=truncated,
            top_phishing_features=top_phish,
            top_legitimate_features=top_legit,
            contribution_totals=totals,
            indicators=detect_indicators(text),
            model_version=self.version,
        )

    @staticmethod
    def _highlight(cleaned: str, c: Contribution) -> HighlightedFeature:
        return HighlightedFeature(
            feature=c.feature,
            label=c.label,
            block=c.block,
            contribution=round(c.contribution, 4),
            spans=token_spans(cleaned, c.feature),
        )
