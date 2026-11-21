"""The Discover API (spec 05; M5 plan section 5).

    GET   /api/initiatives/{id}/discover                           the whole state in one read
    POST  /api/initiatives/{id}/discover/sources?name=<file>       add one PDF (the raw bytes)
    PATCH /api/initiatives/{id}/discover/sources/{source}          change the role of a source
    POST  /api/initiatives/{id}/discover/acknowledge               acknowledge the unread pages
    POST  /api/initiatives/{id}/discover/analyse                   start the analysis run (P-03)
    POST  /api/initiatives/{id}/discover/analyse/retry             run again what did not finish
    GET   /api/initiatives/{id}/discover/pages/{source}/{page}.png one page, drawn from the file

Uploads are sent as the raw bytes of the file (no multipart), read up to a size limit and treated as
data: a file is parsed, never run. Every state-changing route needs the app's own Origin
(loopback_guard.py). The two GETs only read: the state changes nothing, and a page is drawn from the
stored file on request and not kept.

A run is read by asking the runs API again (GET /api/initiatives/{id}/runs/{run}); Cancel is its
cancel route. A start that is refused says why in the plain words Start shows when it is disabled,
and starts nothing. The R1 text is the guard's own.

A personal or document text never appears in a URL: the file name travels in a query value and is
cleaned before it is kept, and a page is addressed by a source id and a number.
"""

import re
from typing import Annotated, Final, NoReturn, cast

from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool

from ai.runs import RunConflict, RunRecord, RunRefused
from discover.config import MAX_UPLOAD_BYTES
from discover.errors import (
    DiscoverError,
    NoSuchSource,
    PageNotRendered,
    RoleRefused,
    SourceRefused,
)
from discover.pipeline import StartRefused
from discover.schemas import DiscoverState, RoleBody
from discover.service import (
    DiscoverRefused,
    DiscoverService,
    NoSuchPage,
)
from repository.errors import (
    RecordNotFound,
    RecordUnreadable,
    RepositoryError,
    UnsafeIdentifier,
    WriteFailed,
)

router = APIRouter()

NO_SUCH_INITIATIVE: Final = "No initiative with that id exists. Nothing was changed."
NO_FILE: Final = "No file was received. Nothing was kept."
MAX_NAME_QUERY: Final = 300
PAGE_NUMBER: Final = re.compile(r"[0-9]{1,6}")

_Name = Annotated[str, Query(max_length=MAX_NAME_QUERY)]


def _service(request: Request) -> DiscoverService:
    return cast(DiscoverService, request.app.state.discover)


def _fail(error: Exception) -> NoReturn:
    """A typed error as an HTTP error. The message already says what failed and what was kept, and
    never repeats a document's text."""
    if isinstance(error, SourceRefused | RoleRefused):
        raise HTTPException(422, str(error)) from None
    if isinstance(error, DiscoverRefused | StartRefused | RunRefused | RunConflict):
        raise HTTPException(409, str(error)) from None
    if isinstance(error, NoSuchSource | NoSuchPage | PageNotRendered):
        raise HTTPException(404, str(error)) from None
    if isinstance(error, RecordNotFound | UnsafeIdentifier):
        raise HTTPException(404, NO_SUCH_INITIATIVE) from None
    if isinstance(error, WriteFailed):
        raise HTTPException(503 if error.retryable else 500, str(error)) from None
    if isinstance(error, RecordUnreadable | RepositoryError | DiscoverError):
        raise HTTPException(500, str(error)) from None
    raise error


async def _read_upload(request: Request) -> bytes:
    """The request body, up to the size limit. A larger file is refused as it arrives."""
    received = bytearray()
    async for chunk in request.stream():
        received.extend(chunk)
        if len(received) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                413,
                f"The file is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB. "
                "It was not added.",
            )
    if not received:
        raise HTTPException(422, NO_FILE)
    return bytes(received)


@router.get("/api/initiatives/{initiative_id}/discover", response_model=DiscoverState)
def get_discover(initiative_id: str, request: Request) -> DiscoverState:
    try:
        return _service(request).state(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.post(
    "/api/initiatives/{initiative_id}/discover/sources",
    response_model=DiscoverState,
    status_code=201,
)
async def add_source(initiative_id: str, request: Request, name: _Name) -> DiscoverState:
    data = await _read_upload(request)
    service = _service(request)
    try:
        # Reading a PDF page by page is slow work: it runs off the event loop, so polling and
        # Cancel on every other initiative are not held up while it runs.
        await run_in_threadpool(service.add_source, initiative_id, name, data)
        return await run_in_threadpool(service.state, initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.patch(
    "/api/initiatives/{initiative_id}/discover/sources/{source_id}",
    response_model=DiscoverState,
)
def change_role(
    initiative_id: str, source_id: str, body: RoleBody, request: Request
) -> DiscoverState:
    service = _service(request)
    try:
        service.set_role(initiative_id, source_id, body.role)
        return service.state(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.post("/api/initiatives/{initiative_id}/discover/acknowledge", response_model=DiscoverState)
def acknowledge(initiative_id: str, request: Request) -> DiscoverState:
    service = _service(request)
    try:
        service.acknowledge_unread(initiative_id)
        return service.state(initiative_id)
    except (RepositoryError, DiscoverError) as error:
        _fail(error)


@router.post("/api/initiatives/{initiative_id}/discover/analyse", response_model=RunRecord)
def analyse(initiative_id: str, request: Request) -> RunRecord:
    try:
        return _service(request).start_analysis(initiative_id)
    except (RepositoryError, DiscoverError, StartRefused, RunRefused, RunConflict) as error:
        _fail(error)


@router.post("/api/initiatives/{initiative_id}/discover/analyse/retry", response_model=RunRecord)
def retry(initiative_id: str, request: Request) -> RunRecord:
    try:
        return _service(request).retry(initiative_id)
    except (RepositoryError, DiscoverError, StartRefused, RunRefused, RunConflict) as error:
        _fail(error)


@router.get("/api/initiatives/{initiative_id}/discover/pages/{source_id}/{page}.png")
def get_page(initiative_id: str, source_id: str, page: str, request: Request) -> Response:
    if not PAGE_NUMBER.fullmatch(page) or int(page) < 1:
        raise HTTPException(404, str(NoSuchPage()))
    try:
        image = _service(request).page_image(initiative_id, source_id, int(page))
    except (RepositoryError, DiscoverError) as error:
        _fail(error)
    return Response(
        content=image.data,
        media_type=image.media_type,
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"},
    )
