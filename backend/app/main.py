from __future__ import annotations

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import analytics, events, health, matches, segments
from app.core.config import settings
from app.core.logging import setup_logging
from app.db import models  # noqa: F401
from app.db.session import Base, engine

setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_storage_dirs()
    Base.metadata.create_all(bind=engine)
    logger.info("Handball Tactical Analytics backend ready. Storage: %s", settings.storage_dir)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "API local de análisis táctico de handball (Modo Sin API / Puente rápido con Gemini)."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router, prefix="/api")
    app.include_router(matches.router, prefix="/api")
    app.include_router(segments.router, prefix="/api")
    app.include_router(events.router, prefix="/api")
    app.include_router(analytics.router, prefix="/api")
    return app


app = create_app()
