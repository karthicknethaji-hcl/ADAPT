"""The FastAPI application. It serves GET /api/health, GET /api/actor (the local user) and the
initiatives API for Home (app/routes/initiatives.py). At start-up it loads the SWIFT PTW reference
initiative in a background thread if it is missing (spec 10 REF-01).

Start it with the launcher, from backend/ with the project venv: `python -m app` (app/launcher.py).
The launcher passes the validated host and port to uvicorn itself, one worker, with proxy headers
off. Do not start it with `uvicorn --host` or `--workers`: that bypasses the APP_HOST check, and
the loopback guard (app/loopback_guard.py) then refuses non-loopback requests but the socket
still binds.

`create_app()` with no settings reads the process environment only, never the real .env, so a test
or a probe cannot load it by accident. `entry_point_settings()` is the one place that passes
config.ENV_FILE. The module attribute `app` is built on first access, once, from those settings.
"""

import contextlib
import functools
from collections.abc import AsyncIterator
from typing import Literal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app import config
from app.actor import Actor, local_actor
from app.config import Settings, load_settings
from app.loopback_guard import LoopbackGuard
from app.routes.initiatives import router as initiatives_router
from app.services.initiatives import InitiativeService
from app.synced_folder import warn_if_synced
from loaders.reference_loader import ProgressCallback, ReferenceLoader
from loaders.reference_manifest import Manifest
from loaders.reference_status import StatusHolder, start_reference_load
from repository.json_store import JsonFileRepository


class HealthResponse(BaseModel):
    status: Literal["ok"]


def create_app(
    settings: Settings | None = None,
    *,
    load_reference: bool = True,
    reference_manifest: Manifest | None = None,
) -> FastAPI:
    """Build the application. Invalid configuration raises ConfigError: the app does not start.

    With no settings it reads the process environment only. It never opens the real .env.

    `load_reference` says whether start-up (the ASGI lifespan) loads the reference initiative. It
    runs only when a server starts the app: a test client that is not used as a context manager
    never runs it. `reference_manifest` is what that load checks the file against; it is the real
    one unless a test passes its own.
    """
    cfg = settings if settings is not None else load_settings()
    warn_if_synced(cfg.data_dir)
    repository = JsonFileRepository(cfg.data_dir)
    status = StatusHolder()

    def make_loader(progress: ProgressCallback) -> ReferenceLoader:
        return ReferenceLoader(
            cfg.data_dir, cfg.demo_data_dir, manifest=reference_manifest, progress=progress
        )

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if load_reference:
            start_reference_load(make_loader, status)
        yield

    # No /docs, /redoc or /openapi.json: the first two load scripts from a CDN, and the product
    # allows no third-party network call (data-and-security rules).
    application = FastAPI(
        title="Blueprint Studio",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    application.state.initiatives = InitiativeService(repository)
    application.state.reference_status = status
    application.include_router(initiatives_router)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[cfg.frontend_origin],
        # PATCH and DELETE are the rename and delete of Home. The guard also requires the app's own
        # Origin on them (loopback_guard.py check 5).
        allow_methods=["GET", "PATCH", "DELETE"],
        allow_headers=["Content-Type"],
    )
    # Added last, so it is the outermost layer: every route and every CORS preflight passes it.
    application.add_middleware(LoopbackGuard, allowed_origin=cfg.frontend_origin)

    @application.get("/api/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(status="ok")

    @application.get("/api/actor", response_model=Actor)
    def actor() -> Actor:
        """The one local user, for the account menu (spec 08 USR-01). There is no login."""
        return local_actor()

    return application


def entry_point_settings() -> Settings:
    """Settings for the running app: the process environment and the real .env file.

    The launcher and the `app` attribute are the entry points that call this. Raises ConfigError.
    """
    return load_settings(config.ENV_FILE)


@functools.cache
def _entry_point_app() -> FastAPI:
    return create_app(entry_point_settings())


def __getattr__(name: str) -> FastAPI:
    if name == "app":
        return _entry_point_app()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
