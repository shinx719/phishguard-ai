"""Health check, model information / metrics and application settings."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import __version__
from app.config import Settings
from app.deps import get_config, get_session, read_app_settings, write_app_settings
from app.errors import ApiError
from app.schemas import AppSettings, ErrorResponse, HealthResponse

router = APIRouter()
LANGUAGE_LIMITATION = {
    "en": "Модель обучена только на англоязычных сообщениях; для русского и других языков её "
    "оценка ненадёжна — в этом случае (и для текста без слов из словаря модели) выводится "
    "предупреждение, уровень риска устанавливается как «средний» и следует ориентироваться "
    "на эвристические индикаторы.",
    "en+ru": "Русскоязычная часть модели обучена на машинном переводе английских корпусов. "
    "На реальных русских сообщениях проверена только доля ложных срабатываний (легитимные "
    "сообщения из открытого Telegram-чата); полнота на реальном русском фишинге не измерена, "
    "поэтому для русского текста выводится предупреждение. Русские служебные уведомления "
    "(заказы, коды подтверждения) модель часто ошибочно относит к фишингу: таких легитимных "
    "сообщений в переведённых корпусах почти нет. Для других языков и для текста "
    "без слов из словаря модели уровень риска устанавливается как «средний».",
}
LIMITATIONS = [
    "Обучающие корпуса в основном старые (Enron, SpamAssassin — 2000-е годы, Nazario — "
    "до 2022 г.): современные приёмы мошенников могут быть представлены слабо.",
    "Легитимные и фишинговые письма взяты из разных корпусов, поэтому модель может частично "
    "опираться на стиль источника, а не на признаки фишинга.",
    "SMS-часть датасета невелика по сравнению с письмами (см. статистику датасета).",
    "Анализируется только текст: заголовки письма, реальный адрес отправителя, вложения и "
    "содержимое сайтов по ссылкам не проверяются.",
    "Вероятность откалибрована на валидационной выборке из того же распределения; на "
    "реальных сообщениях калибровка может отличаться.",
]


def _read_json(path: Path) -> dict | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("/health", response_model=HealthResponse, tags=["system"], summary="Проверка состояния")
def health(request: Request, session: Session = Depends(get_session)) -> HealthResponse:
    try:
        session.execute(text("SELECT 1"))
        db_ok = True
    except Exception:  # noqa: BLE001 - report, do not crash the health check
        db_ok = False
    detector = request.app.state.detector
    return HealthResponse(
        status="ok" if detector is not None and db_ok else "degraded",
        model_loaded=detector is not None,
        model_version=detector.version if detector else None,
        model_error=request.app.state.model_error,
        database=db_ok,
        version=__version__,
    )


@router.get(
    "/model/info",
    tags=["model"],
    summary="Информация о модели",
    responses={503: {"model": ErrorResponse}},
)
def model_info(request: Request, config: Settings = Depends(get_config)) -> dict:
    detector = request.app.state.detector
    if detector is None:
        raise ApiError(
            503, "model_unavailable", request.app.state.model_error or "Модель не загружена"
        )
    dataset = _read_json(config.metrics_dir / "dataset_report.json") or {}
    card = {k: v for k, v in detector.card.items() if k != "artifact_sha256"}
    return {
        **card,
        "artifact_sha256": detector.card.get("artifact_sha256"),
        "dataset_sources": dataset.get("sources"),
        "dataset_statistics": dataset.get("statistics"),
        "dataset_cleaning": dataset.get("cleaning"),
        "dataset_leakage": dataset.get("leakage"),
        "limitations": [
            LANGUAGE_LIMITATION["en+ru" if "ru" in detector.languages else "en"],
            *LIMITATIONS,
        ],
    }


@router.get(
    "/model/metrics",
    tags=["model"],
    summary="Метрики качества моделей",
    responses={404: {"model": ErrorResponse}},
)
def model_metrics(config: Settings = Depends(get_config)) -> dict:
    directory = config.metrics_dir
    comparison = _read_json(directory / "model_comparison.json")
    final = _read_json(directory / "final_model.json")
    if comparison is None or final is None:
        raise ApiError(
            404, "metrics_not_found", "Файлы метрик не найдены: выполните scripts/train.py"
        )
    ablation = _read_json(directory / "ablation.json") or {}
    errors = _read_json(directory / "error_analysis.json") or {}
    return {
        "source": "experiments/metrics (результаты scripts/train.py)",
        "generated_at": final.get("generated_at"),
        "environment": final.get("environment"),
        "feature_config": comparison.get("feature_config"),
        "final_model": final,
        "comparison": comparison.get("models"),
        "ablation": ablation.get("rows"),
        "error_counts": {k: len(v) for k, v in errors.items() if isinstance(v, list)},
        "bilingual": _bilingual_summary(_read_json(directory / "ru_experiments.json")),
    }


EVAL_SETS = ("en_test", "ru_test", "ru_live", "ru_unk", "ru_spam")
EXPERIMENTS = {
    "EXP-01_en_model": "EXP-01: англоязычная модель v1.0",
    "EXP-02_ru_svm": "EXP-02: LinearSVM, только RU",
    "EXP-03_ru_logreg": "EXP-03: Logistic Regression, только RU",
    "EXP-04_joint_linear_svm": "EXP-04: LinearSVM, EN+RU",
    "EXP-04_joint_logistic_regression": "EXP-04: Logistic Regression, EN+RU",
    "EXP-04_joint_linear_svm_balanced": "EXP-04: LinearSVM, EN+RU, выравнивание долей классов",
    "EXP-04_joint_logistic_regression_balanced": (
        "EXP-04: Logistic Regression, EN+RU, выравнивание долей классов"
    ),
}


def _bilingual_summary(report: dict | None) -> dict | None:
    """Compact view of scripts/experiments_ru.py results for the UI (None if not run)."""
    if not report:
        return None
    keep = (
        "precision",
        "recall",
        "f1",
        "roc_auc",
        "pr_auc",
        "false_positive_rate",
        "brier_score",
        "flagged_as_phishing",
        "n",
        "support",
    )

    def slim(res: dict) -> dict:
        return {k: {m: v[m] for m in keep if m in v} for k, v in res.items() if k in EVAL_SETS}

    rows = [
        {"key": key, "title": title, "results": slim(report[key]["results"])}
        for key, title in EXPERIMENTS.items()
        if key in report
    ]
    e5 = (report.get("EXP-05_multilingual_e5") or {}).get("results", {})
    for name, title in (
        ("en_only", "EXP-05: multilingual-e5, обучение только EN"),
        ("joint", "EXP-05: multilingual-e5, EN+RU"),
    ):
        if name in e5:
            rows.append({"key": f"EXP-05_{name}", "title": title, "results": slim(e5[name])})
    final = report.get("final_joint_model") or {}
    return {
        "generated_at": report.get("generated_at"),
        "data": report.get("data"),
        "experiments": rows,
        "final": {
            "model_key": final.get("model_key"),
            "results": slim(final),
            "risk_levels": {k: final[k].get("risk_levels") for k in EVAL_SETS if k in final},
            "paired_test_agreement": final.get("paired_test_agreement"),
            "latency_ms_per_message": final.get("latency_ms_per_message"),
        },
    }


@router.get(
    "/settings", response_model=AppSettings, tags=["system"], summary="Настройки приложения"
)
def get_app_settings(session: Session = Depends(get_session)) -> AppSettings:
    return read_app_settings(session)


@router.put(
    "/settings",
    response_model=AppSettings,
    tags=["system"],
    summary="Изменить настройки приложения",
)
def put_app_settings(payload: AppSettings, session: Session = Depends(get_session)) -> AppSettings:
    return write_app_settings(session, payload)
