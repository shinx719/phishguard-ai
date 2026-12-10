"""Turn a detector result into the API response, explanation text and recommendations."""

from __future__ import annotations

from datetime import UTC, datetime

from app.schemas import (
    AnalysisResponse,
    Explanation,
    Indicator,
    ModelFactor,
    TextSpan,
    Thresholds,
)
from ml.inference.detector import AnalysisResult, HighlightedFeature

RISK_TITLES = {"low": "низкий", "medium": "средний", "high": "высокий"}


def _percent(value: float) -> str:
    if value >= 0.999:
        return "более 99,9%"
    if value < 0.001:
        return "менее 0,1%"
    return f"{value * 100:.1f}%".replace(".", ",")


def _factor(feature: HighlightedFeature) -> ModelFactor:
    return ModelFactor(
        feature=feature.feature,
        label=feature.label,
        block=feature.block,
        contribution=feature.contribution,
        spans=[TextSpan(start=s, end=e) for s, e in feature.spans],
    )


def build_summary(result: AnalysisResult, indicators: list[Indicator]) -> str:
    """Explanation text built only from the real model output and detected indicators."""
    verdict = "фишинговое" if result.is_phishing else "легитимное"
    parts = [
        f"Модель классифицирует сообщение как {verdict}: калиброванная вероятность фишинга "
        f"{_percent(result.phishing_probability)} при пороге классификации "
        f"{_percent(result.decision_threshold)}. Уровень риска — "
        f"{RISK_TITLES[result.risk_level]}."
    ]
    phishing_words = [f.label for f in result.top_phishing_features if f.block != "char"][:3]
    legit_words = [f.label for f in result.top_legitimate_features if f.block != "char"][:3]
    if phishing_words:
        parts.append(
            "Сильнее всего к фишингу склоняют признаки: "
            + ", ".join(f"«{w}»" for w in phishing_words)
            + "."
        )
    if legit_words:
        parts.append("В сторону легитимности: " + ", ".join(f"«{w}»" for w in legit_words) + ".")
    high = [i for i in indicators if i.severity == "high"]
    if indicators:
        parts.append(
            f"Эвристический анализ (отдельно от модели) нашёл индикаторов: {len(indicators)}"
            + (f", из них высокой важности: {len(high)}." if high else ".")
        )
    else:
        parts.append("Эвристический анализ не обнаружил подозрительных индикаторов.")
    if not result.is_phishing and high:
        parts.append(
            "Модель не считает сообщение фишинговым, однако найдены индикаторы "
            "высокой важности — рекомендуется дополнительная проверка."
        )
    if not result.model_applicable:
        parts.append(
            "Сообщение вне области применимости модели (см. предупреждения), поэтому "
            "результат считается неопределённым."
        )
    elif result.risk_level == "medium":
        parts.append("Результат попадает в зону неопределённости модели.")
    return " ".join(parts)


def build_recommendations(result: AnalysisResult, indicators: list[Indicator]) -> list[str]:
    ids = {i.id for i in indicators}
    recs: list[str] = []
    if result.risk_level == "high":
        recs.append("Не отвечайте на сообщение и не выполняйте указанные в нём действия.")
    elif result.risk_level == "medium":
        recs.append(
            "Отнеситесь к сообщению с осторожностью и проверьте его через "
            "официальный канал связи с отправителем."
        )
    else:
        recs.append("Явных признаков фишинга не найдено, но сохраняйте обычную бдительность.")
    if ids & {
        "url_present",
        "url_shortener",
        "url_ip_address",
        "url_punycode",
        "url_suspicious_tld",
        "url_at_symbol",
        "url_many_subdomains",
    }:
        recs.append(
            "Не переходите по ссылкам из сообщения: откройте сайт организации, "
            "набрав адрес вручную или через закладку."
        )
    if "credential_request" in ids:
        recs.append(
            "Никому не сообщайте пароли, коды из SMS и данные банковской карты — "
            "настоящие организации их не запрашивают."
        )
    if "payment_request" in ids:
        recs.append("Не переводите деньги и не оплачивайте «комиссии» по просьбе из сообщения.")
    if "impersonation" in ids and result.risk_level != "low":
        recs.append(
            "Свяжитесь с организацией по телефону или адресу с её официального сайта, "
            "а не из сообщения."
        )
    if result.risk_level == "high":
        recs.append(
            "Сообщите о сообщении в службу безопасности вашей организации или "
            "почтового сервиса и удалите его."
        )
    return recs


def to_response(
    result: AnalysisResult,
    *,
    processing_time_ms: float,
    record_id: int | None,
    created_at: datetime | None,
    text_stored: bool,
) -> AnalysisResponse:
    indicators = [
        Indicator(
            id=d.id,
            category=d.category,
            severity=d.severity,
            title=d.title,
            description=d.description,
            matches=[TextSpan(start=m.start, end=m.end, text=m.text) for m in d.matches],
        )
        for d in result.indicators
    ]
    return AnalysisResponse(
        id=record_id,
        created_at=created_at or datetime.now(UTC),
        verdict="phishing" if result.is_phishing else "legitimate",
        is_phishing=result.is_phishing,
        phishing_probability=round(result.phishing_probability, 6),
        risk_level=result.risk_level,
        thresholds=Thresholds(
            low=result.thresholds["low"],
            decision=result.thresholds["decision"],
            high=result.thresholds["high"],
        ),
        explanation=Explanation(
            summary=build_summary(result, indicators),
            model_factors_phishing=[_factor(f) for f in result.top_phishing_features],
            model_factors_legitimate=[_factor(f) for f in result.top_legitimate_features],
            contribution_totals=result.contribution_totals,
        ),
        indicators=indicators,
        recommendations=build_recommendations(result, indicators),
        analyzed_text=result.cleaned_text,
        language=result.language,
        model_applicable=result.model_applicable,
        warnings=result.warnings,
        truncated=result.truncated,
        model_version=result.model_version,
        processing_time_ms=round(processing_time_ms, 2),
        text_stored=text_stored,
    )


def redact_for_storage(response: AnalysisResponse) -> dict:
    """Stored explanation without any fragment of the message text."""
    data = response.model_dump(mode="json")
    data["analyzed_text"] = None
    for indicator in data["indicators"]:
        indicator["matches"] = []
    for key in ("model_factors_phishing", "model_factors_legitimate"):
        for factor in data["explanation"][key]:
            factor["spans"] = []
    return data
