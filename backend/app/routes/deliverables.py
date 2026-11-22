"""The API of the Overview, Deliverables, Decide and Deliver screens (M8; spec 07).

    GET   /api/initiatives/{id}/overview       next action, pipeline, counts, decisions, activity
    GET   /api/initiatives/{id}/deliverables   the 14 rows with status, contents and formats
    GET   /api/initiatives/{id}/decide         the business case preview (Upcoming)
    GET   /api/initiatives/{id}/deliver        the roadmap preview (Upcoming)
    GET   /api/initiatives/{id}/deliverables/{key}/download?format=   one file (DLV-05)
    GET   /api/initiatives/{id}/deliverables/download-all             one zip (DLV-07)

Every route reads the stored data and keeps nothing, except that the Overview and Decide rebuild
the Home index, a cache (the /api/initiatives decision); a download is built from what is stored. A
refusal is plain text: 404 for an initiative or deliverable that is not there, 409 for a deliverable
that cannot be downloaded (it says why and that nothing was made), 500 for a file that cannot be
read.
"""

from typing import Annotated, NoReturn, cast

from fastapi import APIRouter, HTTPException, Query, Request, Response

from app.routes.discover import _fail as _discover_fail
from deliverables.downloads import (
    Download,
    DownloadService,
    NotDownloadable,
    UnknownDeliverable,
)
from deliverables.schemas import DecideState, DeliverablesState, DeliverState, OverviewState
from deliverables.service import DeliverableService
from discover.errors import DiscoverError
from frame.errors import FrameError
from repository.errors import RepositoryError

router = APIRouter()
BASE = "/api/initiatives/{initiative_id}"


def _fail(error: Exception) -> NoReturn:
    if isinstance(error, FrameError):
        # The message names what failed and what was kept.
        raise HTTPException(500, str(error)) from None
    _discover_fail(error)


def _service(request: Request) -> DeliverableService:
    return cast(DeliverableService, request.app.state.deliverables)


@router.get(f"{BASE}/overview", response_model=OverviewState)
def get_overview(initiative_id: str, request: Request) -> OverviewState:
    try:
        return _service(request).overview(initiative_id)
    except (RepositoryError, DiscoverError, FrameError) as error:
        _fail(error)


@router.get(f"{BASE}/deliverables", response_model=DeliverablesState)
def get_deliverables(initiative_id: str, request: Request) -> DeliverablesState:
    try:
        return _service(request).state(initiative_id)
    except (RepositoryError, DiscoverError, FrameError) as error:
        _fail(error)


@router.get(f"{BASE}/decide", response_model=DecideState)
def get_decide(initiative_id: str, request: Request) -> DecideState:
    try:
        return _service(request).decide(initiative_id)
    except (RepositoryError, DiscoverError, FrameError) as error:
        _fail(error)


@router.get(f"{BASE}/deliver", response_model=DeliverState)
def get_deliver(initiative_id: str, request: Request) -> DeliverState:
    try:
        return _service(request).deliver(initiative_id)
    except (RepositoryError, DiscoverError, FrameError) as error:
        _fail(error)


_Format = Annotated[str, Query(alias="format", max_length=10)]


def _downloads(request: Request) -> DownloadService:
    return cast(DownloadService, request.app.state.downloads)


def _file(made: Download) -> Response:
    return Response(
        made.content,
        media_type=made.media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{made.file_name}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get(f"{BASE}/deliverables/download-all")
def download_all(initiative_id: str, request: Request) -> Response:
    try:
        return _file(_downloads(request).download_all(initiative_id))
    except NotDownloadable as error:
        raise HTTPException(409, str(error)) from None
    except (RepositoryError, DiscoverError, FrameError) as error:
        _fail(error)


@router.get(f"{BASE}/deliverables/{{key}}/download")
def download(initiative_id: str, key: str, request: Request, fmt: _Format) -> Response:
    try:
        return _file(_downloads(request).download(initiative_id, key, fmt))
    except UnknownDeliverable as error:
        raise HTTPException(404, str(error)) from None
    except NotDownloadable as error:
        raise HTTPException(409, str(error)) from None
    except (RepositoryError, DiscoverError, FrameError) as error:
        _fail(error)
