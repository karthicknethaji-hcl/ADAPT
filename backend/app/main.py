"""The FastAPI application. It serves GET /api/health, GET /api/actor (the local user), the
initiatives API for Home (app/routes/initiatives.py), the runs API (app/routes/runs.py), the Frame
API and the Discover API. At
start-up it marks any run a stopped app left running as interrupted (spec 02 AIS-12), and loads the
SWIFT PTW reference initiative in a background thread if it is missing (spec 10 REF-01).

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

from ai.gateway import Gateway
from ai.prompt_loader import PromptError, PromptLibrary
from ai.runs import ModelGateway, RunService
from app import config
from app.actor import Actor, local_actor
from app.config import Settings, load_settings
from app.loopback_guard import LoopbackGuard
from app.routes.deliverables import router as deliverables_router
from app.routes.design import router as design_router
from app.routes.design_refine import router as design_refine_router
from app.routes.discover import router as discover_router
from app.routes.discover_findings import router as discover_findings_router
from app.routes.discover_findings_refine import router as discover_findings_refine_router
from app.routes.discover_refine import router as discover_refine_router
from app.routes.frame import router as frame_router
from app.routes.initiatives import router as initiatives_router
from app.routes.runs import router as runs_router
from app.services.initiatives import InitiativeService
from app.synced_folder import warn_if_synced
from deliverables.downloads import DownloadService
from deliverables.service import DeliverableService
from design import refine as design_refine
from design.refine import DesignRefine
from design.runs import DesignRuns
from design.service import DesignService
from discover.findings_refine_service import FindingsRefineService
from discover.findings_service import FindingsService
from discover.refine_service import DiscoverRefineService
from discover.service import DiscoverService
from frame.pipeline import PROMPT_ID as FRAME_PROMPT_ID
from frame.pipeline import ReviewBounds, review_bounds_from
from frame.service import FrameService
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
    gateway: ModelGateway | None = None,
) -> FastAPI:
    """Build the application. Invalid configuration raises ConfigError: the app does not start.

    With no settings it reads the process environment only. It never opens the real .env.

    `load_reference` says whether start-up (the ASGI lifespan) loads the reference initiative. It
    runs only when a server starts the app: a test client that is not used as a context manager
    never runs it. `reference_manifest` is what that load checks the file against; it is the real
    one unless a test passes its own. `gateway` is what runs call the model through: the real one
    unless a test passes a fake, so no test can reach the network by accident.
    """
    cfg = settings if settings is not None else load_settings()
    warn_if_synced(cfg.data_dir)
    repository = JsonFileRepository(cfg.data_dir)
    status = StatusHolder()
    library = PromptLibrary(cfg.prompt_dir)
    runs = RunService(
        repository,
        library,
        gateway if gateway is not None else Gateway(cfg),
        live_ai_enabled=cfg.live_ai_enabled,
        live_ai_on_reference_data=cfg.live_ai_on_reference_data,
    )

    def make_loader(progress: ProgressCallback) -> ReferenceLoader:
        return ReferenceLoader(
            cfg.data_dir, cfg.demo_data_dir, manifest=reference_manifest, progress=progress
        )

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        runs.recover()
        if load_reference:
            start_reference_load(make_loader, status)
        yield

    # No /docs, /redoc or /openapi.json: the first two load scripts from a CDN, and the product
    # allows no third-party network call (data-and-security rules).
    application = FastAPI(
        title="A.D.A.P.T.",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    discover = DiscoverService(
        repository,
        runs,
        switch_on=cfg.live_ai_on_non_synthetic_data,
        extract_concurrency=cfg.extract_concurrency,
        discover_concurrency=cfg.discover_concurrency,
    )
    application.state.initiatives = InitiativeService(
        repository,
        is_busy=runs.has_active_run,
        computed_open_items=discover.computed_open_item_count,
        open_item_total=lambda initiative_id: application.state.findings.open_item_total(
            initiative_id
        ),
    )
    application.state.runs = runs

    def frame_bounds() -> ReviewBounds | None:
        try:
            return review_bounds_from(library.load(FRAME_PROMPT_ID).meta)
        except PromptError:
            return None  # the bounds only add review warnings; the run reports a broken prompt

    application.state.frame = FrameService(
        repository, runs, review_bounds=frame_bounds, library=library
    )
    application.state.discover = discover
    application.state.findings = FindingsService(
        repository,
        ensure_editable=discover.ensure_editable,
        open_items_computed=discover.computed_items,
    )
    application.state.findings_refine = FindingsRefineService(
        repository,
        runs,
        library,
        application.state.findings,
        ensure_editable=discover.ensure_editable,
    )
    application.state.discover_refine = DiscoverRefineService(
        repository,
        runs,
        discover,
        library=library,
        switch_on=cfg.live_ai_on_non_synthetic_data,
    )
    design_runs = DesignRuns(
        repository,
        runs,
        live_ai_enabled=cfg.live_ai_enabled,
        live_ai_on_reference_data=cfg.live_ai_on_reference_data,
        concurrency=cfg.design_concurrency,
    )
    design_service = DesignService(
        repository,
        runs,
        run_starter=design_runs.start_fitgap,
        suggest_starter=design_runs.start_suggest,
        suggestions_reader=design_runs.suggestions,
        model_refusal=design_runs.model_refusal,
        refine_enabled=design_refine.ENABLED,
    )
    application.state.design = design_service
    application.state.deliverables = DeliverableService(
        repository,
        application.state.initiatives,
        runs,
        discover,
        application.state.findings,
        design_service,
    )
    application.state.downloads = DownloadService(
        repository,
        application.state.deliverables,
        application.state.frame,
        discover,
        application.state.findings,
        design_service,
    )
    application.state.design_refine = DesignRefine(
        repository,
        runs,
        library,
        ensure_not_frozen=design_service.ensure_not_frozen,
        start_recheck=design_runs.start_recheck,
    )
    application.state.reference_status = status
    application.include_router(initiatives_router)
    application.include_router(runs_router)
    application.include_router(frame_router)
    application.include_router(discover_router)
    application.include_router(discover_refine_router)
    application.include_router(discover_findings_router)
    application.include_router(discover_findings_refine_router)
    application.include_router(design_router)
    application.include_router(deliverables_router)
    if design_refine.ENABLED:
        application.include_router(design_refine_router)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[cfg.frontend_origin],
        # PATCH and DELETE are the rename and delete of Home; POST is the cancel of a run. The guard
        # also requires the app's own Origin on them (loopback_guard.py check 5).
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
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
