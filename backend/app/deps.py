"""FastAPI dependencies."""

from __future__ import annotations

from collections.abc import Iterator

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import ApplicationSetting
from app.errors import ApiError
from app.schemas import AppSettings
from ml.inference.detector import PhishingDetector


def get_config(request: Request) -> Settings:
    return request.app.state.settings


def get_session(request: Request) -> Iterator[Session]:
    yield from request.app.state.db.session()


def get_detector(request: Request) -> PhishingDetector:
    detector = request.app.state.detector
    if detector is None:
        raise ApiError(
            503,
            "model_unavailable",
            "Модель не загружена: " + (request.app.state.model_error or "неизвестно"),
        )
    return detector


def read_app_settings(session: Session) -> AppSettings:
    stored = {row.key: row.value for row in session.scalars(select(ApplicationSetting))}
    defaults = AppSettings()
    return AppSettings(
        **{
            name: stored[name] == "true" if name in stored else getattr(defaults, name)
            for name in AppSettings.model_fields
        }
    )


def write_app_settings(session: Session, settings: AppSettings) -> AppSettings:
    for name, value in settings.model_dump().items():
        row = session.scalar(select(ApplicationSetting).where(ApplicationSetting.key == name))
        if row is None:
            session.add(ApplicationSetting(key=name, value=str(value).lower()))
        else:
            row.value = str(value).lower()
    session.commit()
    return read_app_settings(session)
