"""FastAPI application factory. Run: uvicorn app.main:app --app-dir backend"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app import __version__
from app.config import Settings, get_settings
from app.db import Database, ModelVersion
from app.errors import error_payload, register_error_handlers
from app.routers import analyze, history, statistics, system
from ml.inference.detector import ModelNotAvailableError, PhishingDetector

logger = logging.getLogger("phishguard")
API_PREFIX = "/api/v1"


def _load_detector(app: FastAPI, settings: Settings) -> None:
    app.state.detector, app.state.model_error = None, None
    try:
        app.state.detector = PhishingDetector.load(settings.model_dir)
        logger.info("Model %s loaded", app.state.detector.version)
    except ModelNotAvailableError as exc:
        app.state.model_error = str(exc)
        logger.error("Model not available: %s", exc)


def _register_model_version(app: FastAPI) -> None:
    detector = app.state.detector
    if detector is None:
        return
    with app.state.db.session_factory() as session:
        exists = session.scalar(
            select(ModelVersion).where(ModelVersion.version == detector.version)
        )
        if exists is None:
            card = detector.card
            session.add(
                ModelVersion(
                    name=card.get("name", "PhishGuard AI"),
                    version=detector.version,
                    algorithm=card.get("algorithm", ""),
                    metrics=card.get("metrics_test", {}),
                    dataset_version=card.get("dataset", {}).get("sha256_12", ""),
                )
            )
            session.commit()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if settings.database_url.startswith("sqlite:///"):
            Path(settings.database_url.removeprefix("sqlite:///")).parent.mkdir(
                parents=True, exist_ok=True
            )
        app.state.db = Database(settings.database_url)
        app.state.db.create_all()
        _load_detector(app, settings)  # loaded once, reused by every request
        _register_model_version(app)
        yield
        app.state.db.engine.dispose()

    app = FastAPI(
        title="PhishGuard AI API",
        version=__version__,
        description="Выявление фишинговых сообщений методами машинного обучения (курсовая работа).",
        lifespan=lifespan,
        docs_url="/docs",
        openapi_url=f"{API_PREFIX}/openapi.json",
    )
    app.state.settings = settings

    @app.middleware("http")
    async def limit_body_size(request: Request, call_next):
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > settings.max_request_bytes:
            return JSONResponse(error_payload("payload_too_large", "Слишком большой запрос"), 413)
        return await call_next(request)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_error_handlers(app)
    for module in (system, analyze, history, statistics):
        app.include_router(module.router, prefix=API_PREFIX)
    return app


app = create_app()
