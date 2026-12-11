import json

import numpy as np
import pytest

from ml.inference.detector import (
    ARTIFACT_NAME,
    CARD_NAME,
    ModelNotAvailableError,
    PhishingDetector,
)


def test_load_and_classify(toy_model_dir):
    detector = PhishingDetector.load(toy_model_dir)
    phishing = detector.analyze("Dear customer, verify your password at http://bit.ly/zz now")
    legit = detector.analyze("Hi team, the meeting is moved to Thursday, agenda attached")
    assert phishing.phishing_probability > legit.phishing_probability
    assert phishing.is_phishing and not legit.is_phishing
    assert phishing.risk_level in {"medium", "high"}
    assert legit.risk_level == "low"
    assert phishing.model_version == "test"


def test_contributions_are_faithful(toy_model_dir):
    """Intercept + sum of block contributions must equal the model decision score."""
    detector = PhishingDetector.load(toy_model_dir)
    text = "Urgent: verify your account at http://bit.ly/q1"
    result = detector.analyze(text)
    X = detector.features.transform([text])  # noqa: N806
    decision = float(detector.classifier.decision_function(X)[0])
    assert np.isclose(sum(result.contribution_totals.values()), decision, atol=1e-3)
    assert all(f.contribution > 0 for f in result.top_phishing_features)
    assert all(f.contribution < 0 for f in result.top_legitimate_features)


def test_feature_spans_match_text(toy_model_dir):
    detector = PhishingDetector.load(toy_model_dir)
    result = detector.analyze("Please VERIFY your password at http://bit.ly/abc")
    for feature in result.top_phishing_features + result.top_legitimate_features:
        for start, end in feature.spans:
            assert 0 <= start < end <= len(result.cleaned_text)


def test_non_english_warning(toy_model_dir):
    result = PhishingDetector.load(toy_model_dir).analyze("Ваша карта заблокирована")
    assert result.language == "ru"
    assert not result.model_applicable
    assert result.risk_level == "medium"
    assert len(result.warnings) >= 2


def test_bilingual_model_accepts_russian_with_limitation_warning(bilingual_model_dir):
    detector = PhishingDetector.load(bilingual_model_dir)
    result = detector.analyze(
        "Ваша карта заблокирована, подтвердите данные по ссылке http://bank-7.top срочно"
    )
    assert result.language == "ru"
    assert result.model_applicable
    assert result.is_phishing
    assert any("машинном переводе" in w for w in result.warnings)
    legit = detector.analyze("Привет, встреча переносится на четверг")
    assert legit.model_applicable and not legit.is_phishing


def test_bilingual_model_has_no_warning_for_english(bilingual_model_dir):
    result = PhishingDetector.load(bilingual_model_dir).analyze(
        "Your order has shipped and will arrive on Monday"
    )
    assert result.model_applicable
    assert result.warnings == []


def test_out_of_vocabulary_text_is_uncertain(toy_model_dir):
    result = PhishingDetector.load(toy_model_dir).analyze("qwzx vbnmq plokij")
    assert not result.model_applicable
    assert result.risk_level == "medium"
    assert any("словаря" in w for w in result.warnings)


def test_placeholder_char_fragment_is_labelled():
    from ml.inference.explain import humanize

    assert humanize("char:ltok")[1] == "«ltok» — часть метки [ссылка]"
    assert humanize("char:the ")[1] == "«the » (фрагмент символов)"


def test_empty_text_rejected(toy_model_dir):
    with pytest.raises(ValueError):
        PhishingDetector.load(toy_model_dir).analyze("   ")


def test_missing_files(tmp_path):
    with pytest.raises(ModelNotAvailableError):
        PhishingDetector.load(tmp_path)


def test_tampered_artifact_rejected(toy_model_dir, tmp_path):
    (tmp_path / ARTIFACT_NAME).write_bytes((toy_model_dir / ARTIFACT_NAME).read_bytes() + b"x")
    (tmp_path / CARD_NAME).write_text(
        (toy_model_dir / CARD_NAME).read_text(encoding="utf-8"), encoding="utf-8"
    )
    with pytest.raises(ModelNotAvailableError, match="Integrity"):
        PhishingDetector.load(tmp_path)


def test_card_contains_hash(toy_model_dir):
    card = json.loads((toy_model_dir / CARD_NAME).read_text(encoding="utf-8"))
    assert len(card["artifact_sha256"]) == 64
