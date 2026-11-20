"""The FastAPI application. M0 serves one route: GET /api/health.

Run (from backend/): uvicorn app.main:app --host 127.0.0.1 --port 8000

`create_app()` with no settings reads the process environment only, never the real .env, so a test
or a probe cannot load it by accident. The module attribute `app` is the entry point uvicorn
imports: it is built on first access, once, and it is the one place that passes config.ENV_FILE.
"""

import functools
from typing import Literal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app import config
from app.config import Settings, load_settings


class HealthResponse(BaseModel):
    status: Literal["ok"]


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the application. Invalid configuration raises ConfigError: the app does not start.

    With no settings it reads the process environment only. It never opens the real .env.
    """
    cfg = settings if settings is not None else load_settings()
    application = FastAPI(title="Blueprint Studio")
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[cfg.frontend_origin],
        allow_methods=["GET"],
        allow_headers=[],
    )

    @application.get("/api/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(status="ok")

    return application


@functools.cache
def _entry_point_app() -> FastAPI:
    # The only place in this module that reads the real .env (config.ENV_FILE, looked up now).
    return create_app(load_settings(config.ENV_FILE))


def __getattr__(name: str) -> FastAPI:
    if name == "app":
        return _entry_point_app()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
