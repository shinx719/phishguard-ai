"""History of analyses: list with filters/search, view, delete, clear."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import String, cast, delete, func, or_, select
from sqlalchemy.orm import Session

from app.db import Analysis
from app.deps import get_session
from app.errors import ApiError
from app.schemas import (
    AnalysisResponse,
    DeletedResponse,
    ErrorResponse,
    HistoryItem,
    HistoryPage,
    RiskLevel,
    Verdict,
)

router = APIRouter(prefix="/history", tags=["history"])
NOT_FOUND = {404: {"model": ErrorResponse}}


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _item(record: Analysis) -> HistoryItem:
    preview = None
    if record.message_text:
        flat = " ".join(record.message_text.split())
        preview = flat[:120] + ("…" if len(flat) > 120 else "")
    return HistoryItem(
        id=record.id,
        created_at=_as_utc(record.created_at),
        verdict=record.predicted_class,
        risk_level=record.risk_level,
        phishing_probability=record.model_score,
        indicator_ids=list(record.detected_indicators or []),
        message_length=record.message_length,
        language=record.language,
        model_version=record.model_version,
        processing_time_ms=record.processing_time_ms,
        text_stored=record.message_text is not None,
        preview=preview,
    )


@router.get("", response_model=HistoryPage, summary="История проверок")
def list_history(
    session: Session = Depends(get_session),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    verdict: Verdict | None = None,
    risk_level: RiskLevel | None = None,
    search: str | None = Query(
        None, max_length=100, description="Поиск по сохранённому тексту и индикаторам"
    ),
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> HistoryPage:
    conditions = []
    if verdict:
        conditions.append(Analysis.predicted_class == verdict)
    if risk_level:
        conditions.append(Analysis.risk_level == risk_level)
    if date_from:
        conditions.append(Analysis.created_at >= date_from)
    if date_to:
        conditions.append(Analysis.created_at <= date_to)
    if search and search.strip():
        # Bound parameters: SQLAlchemy escapes the value, no string concatenation in SQL.
        pattern = f"%{search.strip()}%"
        conditions.append(
            or_(
                Analysis.message_text.ilike(pattern),
                cast(Analysis.detected_indicators, String).ilike(pattern),
            )
        )
    total = session.scalar(select(func.count()).select_from(Analysis).where(*conditions)) or 0
    records = session.scalars(
        select(Analysis)
        .where(*conditions)
        .order_by(Analysis.created_at.desc(), Analysis.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return HistoryPage(
        items=[_item(r) for r in records], total=total, page=page, page_size=page_size
    )


@router.get(
    "/{analysis_id}", response_model=AnalysisResponse, responses=NOT_FOUND, summary="Запись истории"
)
def get_history_item(analysis_id: int, session: Session = Depends(get_session)):
    record = session.get(Analysis, analysis_id)
    if record is None:
        raise ApiError(404, "not_found", "Запись не найдена")
    data = dict(record.explanation)
    data.update(
        id=record.id,
        created_at=_as_utc(record.created_at),
        text_stored=record.message_text is not None,
    )
    return AnalysisResponse.model_validate(data)


@router.delete("/{analysis_id}", status_code=204, responses=NOT_FOUND, summary="Удалить запись")
def delete_history_item(analysis_id: int, session: Session = Depends(get_session)) -> Response:
    record = session.get(Analysis, analysis_id)
    if record is None:
        raise ApiError(404, "not_found", "Запись не найдена")
    session.delete(record)
    session.commit()
    return Response(status_code=204)


@router.delete("", response_model=DeletedResponse, summary="Очистить историю")
def clear_history(session: Session = Depends(get_session)) -> DeletedResponse:
    deleted = session.execute(delete(Analysis)).rowcount or 0
    session.commit()
    return DeletedResponse(deleted=deleted)
