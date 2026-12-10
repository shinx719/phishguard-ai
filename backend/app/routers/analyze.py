"""POST /analyze and POST /analyze/batch."""

from __future__ import annotations

import csv
import io
import time

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import Analysis
from app.deps import get_config, get_detector, get_session, read_app_settings
from app.errors import ApiError
from app.schemas import (
    AnalysisResponse,
    AnalyzeRequest,
    BatchItem,
    BatchResponse,
    ErrorResponse,
)
from app.services.analysis import redact_for_storage, to_response
from ml.inference.detector import PhishingDetector

router = APIRouter(tags=["analysis"])
ERRORS = {
    413: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    503: {"model": ErrorResponse},
}


def check_length(text: str, limit: int) -> None:
    if len(text) > limit:
        raise ApiError(
            413,
            "message_too_long",
            f"Сообщение длиннее {limit} символов",
            {"length": len(text), "limit": limit},
        )


@router.post(
    "/analyze", response_model=AnalysisResponse, responses=ERRORS, summary="Анализ сообщения"
)
def analyze(
    request: AnalyzeRequest,
    session: Session = Depends(get_session),
    detector: PhishingDetector = Depends(get_detector),
    config: Settings = Depends(get_config),
) -> AnalysisResponse:
    check_length(request.text, config.max_message_chars)
    start = time.perf_counter()
    result = detector.analyze(request.text)
    elapsed_ms = (time.perf_counter() - start) * 1000
    settings = read_app_settings(session)
    save = request.save_to_history and settings.history_enabled
    response = to_response(
        result,
        processing_time_ms=elapsed_ms,
        record_id=None,
        created_at=None,
        text_stored=save and request.store_text,
    )
    if not save:
        return response
    record = Analysis(
        message_text=request.text if request.store_text else None,
        message_length=len(request.text),
        language=result.language,
        predicted_class=response.verdict,
        risk_level=response.risk_level,
        model_score=response.phishing_probability,
        detected_indicators=[i.id for i in response.indicators],
        explanation={},
        model_version=response.model_version,
        processing_time_ms=response.processing_time_ms,
        created_at=response.created_at,
    )
    session.add(record)
    session.flush()
    response.id = record.id
    record.explanation = (
        response.model_dump(mode="json") if request.store_text else redact_for_storage(response)
    )
    session.commit()
    return response


def _read_rows(raw: bytes, max_rows: int) -> list[str]:
    try:
        content = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ApiError(422, "invalid_encoding", "CSV-файл должен быть в кодировке UTF-8") from exc
    try:
        rows = list(csv.reader(io.StringIO(content)))
    except csv.Error as exc:
        raise ApiError(422, "invalid_csv", "Не удалось разобрать CSV-файл") from exc
    if not rows:
        raise ApiError(422, "empty_csv", "CSV-файл пуст")
    header = [h.strip().lower() for h in rows[0]]
    column = header.index("text") if "text" in header else 0
    body = rows[1:] if "text" in header else rows
    texts = [row[column] if column < len(row) else "" for row in body]
    if len(texts) > max_rows:
        raise ApiError(
            413,
            "too_many_rows",
            f"Не более {max_rows} строк в файле",
            {"rows": len(texts), "limit": max_rows},
        )
    return texts


@router.post(
    "/analyze/batch",
    response_model=BatchResponse,
    responses=ERRORS,
    summary="Пакетный анализ CSV (колонка text или первая колонка)",
)
def analyze_batch(
    file: UploadFile = File(..., description="CSV в UTF-8"),
    detector: PhishingDetector = Depends(get_detector),
    settings: Settings = Depends(get_config),
) -> BatchResponse:
    # sync endpoint: runs in the threadpool, so CPU-bound inference does not block the loop
    raw = file.file.read(settings.batch_max_bytes + 1)
    if len(raw) > settings.batch_max_bytes:
        raise ApiError(413, "file_too_large", f"Файл больше {settings.batch_max_bytes // 1000} КБ")
    texts = _read_rows(raw, settings.batch_max_rows)
    start = time.perf_counter()
    items: list[BatchItem] = []
    for row, text in enumerate(texts, start=1):
        preview = " ".join(text.split())[:80]
        if not text.strip():
            items.append(
                BatchItem(
                    row=row,
                    text_preview="",
                    verdict=None,
                    phishing_probability=None,
                    risk_level=None,
                    indicator_ids=[],
                    error="Пустой текст",
                )
            )
            continue
        if len(text) > settings.max_message_chars:
            items.append(
                BatchItem(
                    row=row,
                    text_preview=preview,
                    verdict=None,
                    phishing_probability=None,
                    risk_level=None,
                    indicator_ids=[],
                    error="Слишком длинный текст",
                )
            )
            continue
        result = detector.analyze(text)
        items.append(
            BatchItem(
                row=row,
                text_preview=preview,
                verdict="phishing" if result.is_phishing else "legitimate",
                phishing_probability=round(result.phishing_probability, 6),
                risk_level=result.risk_level,
                indicator_ids=[i.id for i in result.indicators],
            )
        )
    analyzed = [i for i in items if i.error is None]
    return BatchResponse(
        total=len(items),
        analyzed=len(analyzed),
        failed=len(items) - len(analyzed),
        phishing=sum(i.verdict == "phishing" for i in analyzed),
        items=items,
        model_version=detector.version,
        processing_time_ms=round((time.perf_counter() - start) * 1000, 2),
    )
