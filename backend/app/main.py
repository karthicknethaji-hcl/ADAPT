"""The FastAPI application. M0 serves one route: GET /api/health.

Run (from backend/): uvicorn app.main:app --host 127.0.0.1 --port 8000

`app` is built on first access, not at import, so importing this module (for example in a test)
never reads the real environment file. It is built once and reused. uvicorn reads it at start.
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

    With no settings it reads the real .env (config.ENV_FILE, looked up at call time).
    """
    cfg = settings if settings is not None else load_settings(config.ENV_FILE)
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
def _default_app() -> FastAPI:
    return create_app()


def __getattr__(name: str) -> FastAPI:
    if name == "app":
        return _default_app()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
