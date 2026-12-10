"""Usage statistics of user analyses (separate from model quality metrics)."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.db import Analysis
from app.deps import get_session
from app.schemas import DailyCount, IndicatorFrequency, StatisticsResponse
from ml.features.indicators import CONTENT_RULES, STYLE_RULES, URL_RULES

router = APIRouter(tags=["statistics"])
INDICATOR_TITLES = {
    r.id: r.title for r in (*CONTENT_RULES, *URL_RULES.values(), *STYLE_RULES.values())
}


@router.get("/statistics", response_model=StatisticsResponse, summary="Статистика проверок")
def statistics(
    session: Session = Depends(get_session),
    days: int = Query(30, ge=1, le=365, description="Период для динамики проверок"),
) -> StatisticsResponse:
    total = session.scalar(select(func.count(Analysis.id))) or 0
    by_class = dict(
        session.execute(
            select(Analysis.predicted_class, func.count()).group_by(Analysis.predicted_class)
        ).all()
    )
    by_risk = dict(
        session.execute(
            select(Analysis.risk_level, func.count()).group_by(Analysis.risk_level)
        ).all()
    )
    average = session.scalar(select(func.avg(Analysis.processing_time_ms)))

    since = datetime.now(UTC) - timedelta(days=days - 1)
    since = since.replace(hour=0, minute=0, second=0, microsecond=0)
    day = func.date(Analysis.created_at)
    rows = session.execute(
        select(
            day, func.count(), func.sum(case((Analysis.predicted_class == "phishing", 1), else_=0))
        )
        .where(Analysis.created_at >= since)
        .group_by(day)
        .order_by(day)
    ).all()
    per_day = {str(d): (int(t), int(p or 0)) for d, t, p in rows}
    daily = []
    for offset in range(days):
        date = (since + timedelta(days=offset)).date().isoformat()
        t, p = per_day.get(date, (0, 0))
        daily.append(DailyCount(date=date, total=t, phishing=p, legitimate=t - p))

    counter: Counter[str] = Counter()
    for (ids,) in session.execute(select(Analysis.detected_indicators)):
        counter.update(set(ids or []))
    frequency = [
        IndicatorFrequency(id=i, title=INDICATOR_TITLES.get(i, i), count=c)
        for i, c in counter.most_common()
    ]
    return StatisticsResponse(
        total=total,
        phishing=int(by_class.get("phishing", 0)),
        legitimate=int(by_class.get("legitimate", 0)),
        by_risk_level={lvl: int(by_risk.get(lvl, 0)) for lvl in ("low", "medium", "high")},
        daily=daily,
        indicator_frequency=frequency,
        average_processing_time_ms=round(float(average), 2) if average is not None else None,
    )
